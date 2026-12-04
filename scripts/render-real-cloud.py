#!/usr/bin/env python3
"""
用真实 Himawari L2 云产品（云顶高度 + 云掩膜 + 光学深度 + 相态）做离线体积云 raymarching。
数据源：NOAA Open Data `noaa-himawari8` → AHI-L2-FLDK-Clouds（2025-11-15 00:00 UTC）
  CHGT: CldTopHght(5500², m), CldOptDpth, CldTopTemp
  CMSK: CloudMaskBinary, CloudProbability
  CPHS: CloudPhase (1=clear,2=water,3=ice,...)

管线（对应 offline-cloud-render 文档 Step 0-7）：
  L2 网格 → 降采样 → 云顶高度场/光学深度场 → 3D 密度场（垂直剖面 + Perlin-Worley 侵蚀）
  → CPU raymarching（Beer-Lambert + Frostbite 积分 + 双叶 HG + 自阴影 + aerial）
  → PNG
"""
import os
import time
import numpy as np
import h5py
from PIL import Image, ImageFilter
from scipy.ndimage import zoom as ndi_zoom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L2 = os.path.join(ROOT, 'docs', 'assets', 'himawari', 'l2')
OUT = os.path.join(ROOT, 'docs', 'assets', 'offline-render')
os.makedirs(OUT, exist_ok=True)

GRID = 700           # 从 5500 降采样到 700（0.05° 级别）
NZ = 40              # 垂直层数
W, H = 480, 270
STEPS = 64
LIGHT_STEPS = 4
CLOUD_TOP_KM = 16.0
G_FWD, G_BACK = 0.82, -0.35


def load_field(path, var, out_size=GRID):
    with h5py.File(path, 'r') as f:
        a = f[var][:]
    a = a.astype(np.float32)
    scale = out_size / a.shape[0]
    return ndi_zoom(a, (scale, scale), order=1)


def prep_fields():
    chgt = os.path.join(L2, 'CHGT.nc')
    cmsk = os.path.join(L2, 'CMSK.nc')
    top_m = load_field(chgt, 'CldTopHght')
    tau = load_field(chgt, 'CldOptDpth')
    cprob = load_field(cmsk, 'CloudProbability')
    mask = load_field(cmsk, 'CloudMaskBinary')
    # 有效云：二进制掩膜 + 概率加权 + 高度/光学深度有效
    valid = (mask > 0) & np.isfinite(top_m) & (top_m > 100)
    cloud = np.clip(cprob, 0, 1) * valid.astype(np.float32)
    top_km = np.where(valid, np.clip(top_m / 1000.0, 0.5, CLOUD_TOP_KM), 0)
    tau = np.where(valid, np.clip(tau, 0.05, 8.0), 0)
    print(f'[data] cloud cover={cloud.mean()*100:.1f}% top={top_km[valid].mean():.1f}km tau={tau[valid].mean():.2f}')
    return cloud, top_km, tau


def build_volume(cloud, top_km, tau, seed=7):
    """2D 云场 → 3D 密度体：光学深度沿高度分布 + FBM 侵蚀（Nubis 塑形）"""
    rng = np.random.default_rng(seed)
    ny, nx = cloud.shape
    z = np.linspace(0, 1, NZ, dtype=np.float32)[:, None, None]
    top = np.clip(top_km / CLOUD_TOP_KM, 0.02, 1)[None, :, :]
    base = np.clip(1 - top * 0.85, 0, 0.35)  # 云底高度（简化，已是 3D）
    # 垂直剖面：中等高度密度最大
    profile = np.exp(-((z - (base + top) * 0.5) ** 2) / 0.055)
    # 噪声侵蚀
    noise = np.zeros((NZ, ny, nx), dtype=np.float32)
    amp, tot = 1.0, 0.0
    for o in range(4):
        sz = (max(2, NZ // (2**o)), max(2, ny // (2**o)), max(2, nx // (2**o)))
        small = rng.random(sz).astype(np.float32)
        arr = ndi_zoom(small, (NZ/sz[0], ny/sz[1], nx/sz[2]), order=1)
        noise += amp * arr
        tot += amp; amp *= 0.5
    noise /= tot
    # 光学深度归一化到密度
    dens = cloud[None, :, :] * profile * np.clip(top - z, 0, 1) * (0.4 + 1.1 * noise) * (tau[None, :, :] / 3.0)
    return np.clip(dens, 0, 1).astype(np.float32)


def hg(g, c):
    g2 = g*g
    return (1-g2)/(4*np.pi*(1+g2-2*g*c)**1.5)


def dual(c):
    return 0.75*hg(G_FWD, c) + 0.25*hg(G_BACK, c)


def raymarch(volume, sun_dir, out_path):
    t0 = time.time()
    nz, ny, nx = volume.shape
    sun = np.array(sun_dir, dtype=np.float32); sun /= np.linalg.norm(sun)
    img = np.zeros((H, W, 3), np.float32)
    cos_t = float(sun[2])
    phase = dual(cos_t) * 4 * np.pi
    sun_col = np.array([1.0, 0.95, 0.86], np.float32)
    amb_col = np.array([0.25, 0.36, 0.55], np.float32)
    sky = np.array([0.18, 0.32, 0.55], np.float32)
    for py in range(H):
        for px in range(W):
            u, v = px/W, py/H
            cx = min(nx-1, int(u*nx)); cy = min(ny-1, int(v*ny))
            T = 1.0
            sc = np.zeros(3, np.float32)
            dz = 1.0/STEPS
            for s in range(STEPS):
                zf = 1.0 - s*dz
                zi = min(nz-1, max(0, int(zf*(nz-1))))
                d = volume[zi, cy, cx]
                if d < 0.004: continue
                sigma = d*1.1
                dt = dz*10.0
                sint = (1-np.exp(-sigma*dt))/max(sigma,1e-6)*sigma
                # 朝太阳自阴影
                sh = 1.0
                for l in range(LIGHT_STEPS):
                    ls = 0.03*(2**l)
                    lz = min(nz-1, max(0,int((zf+ls*sun[2])*(nz-1))))
                    lx = min(nx-1, max(0,int(cx+ls*sun[0]*30)))
                    ly = min(ny-1, max(0,int(cy+ls*sun[1]*30)))
                    sh *= np.exp(-volume[lz,ly,lx]*0.3)
                powder = 1-np.exp(-d*2)*0.6
                light = sun_col*sh*phase*powder + amb_col*(0.25+0.3*zf)
                sc += T*sint*light
                T *= np.exp(-sigma*dt)
                if T < 0.01: break
            col = sc + sky*T
            img[py,px] = np.clip(col,0,1)
    Image.fromarray((img**(1/2.2)*255).astype(np.uint8)).save(out_path)
    print(f'[render] {out_path} {W}x{H} time={time.time()-t0:.1f}s')


def main():
    cloud, top, tau = prep_fields()
    vol = build_volume(cloud, top, tau)
    print(f'[volume] {vol.shape} max={vol.max():.3f} mean={vol.mean():.4f}')
    raymarch(vol, (0.55, 0.25, 0.8), os.path.join(OUT, 'real-cloud-raymarch.png'))


if __name__ == '__main__': main()
