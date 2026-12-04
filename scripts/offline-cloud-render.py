#!/usr/bin/env python3
"""
离线体积云渲染最小验证（CPU raymarching，无 Three.js / 无实时引擎）。

管线：
  1. Himawari 真彩色圆盘 → 云掩膜（亮区=云）与云顶高度近似（亮度/温度代理）
  2. 用 Perlin-Worley 噪声在球壳内雕刻 3D 密度场（Nubis 2015 思路）
  3. CPU raymarching：Beer-Lambert 透射 + 能量守恒散射积分（Frostbite 2016）
     + 双叶 HG 相位 + 朝太阳 4 次指数步长自阴影 + aerial perspective
  4. 输出 PNG（可升到 4K，先低分辨率验证）

这不是实时渲染，是"长时间渲染"的离线路径：每像素数百次采样，逐像素积分。
"""
import os
import sys
import time
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import zoom as ndi_zoom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'docs', 'assets', 'himawari', 'himawari-2200.png')
OUT_DIR = os.path.join(ROOT, 'docs', 'assets', 'offline-render')
os.makedirs(OUT_DIR, exist_ok=True)

# ---- 可调参数（对应 shader uniform）----
W, H = 320, 180          # 验证分辨率；最终可放大到 3840×2160
STEPS = 48               # 视线步进次数
LIGHT_STEPS = 4          # 朝太阳自阴影次数
CLOUD_BOTTOM, CLOUD_TOP = 1.0, 16.0   # km
G_FORWARD, G_BACK = 0.82, -0.35        # 双叶 HG
POWDER = 0.65
AERIAL_STRENGTH = 0.35


def fbm_noise(shape, seed=7):
    """生成 3D FBM 噪声（Perlin 近似：多尺度随机场平滑叠加）"""
    rng = np.random.default_rng(seed)
    d, h, w = shape
    out = np.zeros(shape, dtype=np.float32)
    amp = 1.0
    total = 0.0
    for oct_ in range(4):
        sz = (max(2, d // (2 ** oct_)), max(2, h // (2 ** oct_)), max(2, w // (2 ** oct_)))
        small = rng.random(sz).astype(np.float32)
        # 三线性放大（scipy zoom）
        arr = ndi_zoom(small, (d / sz[0], h / sz[1], w / sz[2]), order=1)
        out += amp * arr
        total += amp
        amp *= 0.5
    return out / total


def build_density_field(cloud_mask, cloud_top_km):
    """把 2D 云掩膜 + 云顶高度场扩展成 3D 密度体（Nubis 式球壳）"""
    ny, nx = cloud_mask.shape
    nz = 48
    field = np.zeros((nz, ny, nx), dtype=np.float32)
    noise = fbm_noise((nz, ny, nx))
    # 垂直剖面：积云 gamma 状（中低层密度高），卷云顶部薄
    z_norm = np.linspace(0, 1, nz, dtype=np.float32)[:, None, None]
    profile = np.exp(-((z_norm - 0.45) ** 2) / 0.12) * (1 - z_norm * 0.3)
    top_norm = np.clip(cloud_top_km / CLOUD_TOP, 0.05, 1.0)[None, :, :]
    mask = cloud_mask[None, :, :]
    field = mask * profile * np.clip(top_norm - z_norm, 0, 1) * (0.55 + 0.85 * noise)
    return np.clip(field, 0, 1)


def hg(g, cos_theta):
    """Henyey-Greenstein 相位函数"""
    g2 = g * g
    return (1 - g2) / (4 * np.pi * (1 + g2 - 2 * g * cos_theta) ** 1.5)


def dual_hg(cos_theta):
    return 0.75 * hg(G_FORWARD, cos_theta) + 0.25 * hg(G_BACK, cos_theta)


def raymarch(cloud_mask, top_km, sun_dir, out_path):
    """逐像素 raymarching：真正的体积积分，不是贴图"""
    t_start = time.time()
    field = build_density_field(cloud_mask, top_km)
    nz, ny, nx = field.shape
    # 相机：太空俯视，视线近似正交（球壳局部展开），太阳从右上
    sun = np.array(sun_dir, dtype=np.float32)
    sun /= np.linalg.norm(sun)
    img = np.zeros((H, W, 3), dtype=np.float32)

    # 背景：深空渐变（简化；正式版换 HDR 星空）
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.stack([0.01 + 0.02 * (yy / H), 0.015 + 0.03 * (yy / H), 0.03 + 0.06 * (yy / H)], axis=-1)

    for py in range(H):
        for px in range(W):
            # 映射到圆盘坐标
            u = px / W
            v = py / H
            cx = int(u * nx) % nx
            cy = int(v * ny) % ny
            if cloud_mask[cy, cx] < 0.02:
                img[py, px] = bg[py, px]
                continue

            transmittance = 1.0
            scattered = np.zeros(3, dtype=np.float32)
            # 视线方向：从太空向下穿过球壳（z 从顶到底）
            dz = -1.0 / STEPS
            for s in range(STEPS):
                z = 1.0 - s * dz * -1  # 1 → 0
                zi = int(np.clip(z, 0, 0.999) * (nz - 1))
                dens = field[zi, cy, cx]
                if dens < 0.005:
                    continue
                sigma = dens * 0.9
                dt = 1.0 / STEPS
                # 能量守恒散射积分（Frostbite）
                sigma_e = max(1e-6, sigma)
                s_int = (1.0 - np.exp(-sigma_e * dt)) / sigma_e * sigma
                # 朝太阳二次 march 求自阴影
                shadow = 1.0
                for l in range(LIGHT_STEPS):
                    lstep = 0.02 * (2 ** l)
                    lz = int(np.clip(z + lstep * sun[2], 0, 0.999) * (nz - 1))
                    lx = int(np.clip(cx + lstep * sun[0] * 20, 0, nx - 1))
                    ly = int(np.clip(cy + lstep * sun[1] * 20, 0, ny - 1))
                    shadow *= np.exp(-field[lz, ly, lx] * 0.25)
                cos_t = float(sun[2])  # 简化：视线近似 -z
                phase = dual_hg(cos_t) * 4 * np.pi
                powder = 1.0 - np.exp(-dens * 2.0) * POWDER
                sun_color = np.array([1.0, 0.96, 0.88], dtype=np.float32)
                ambient = np.array([0.28, 0.38, 0.55], dtype=np.float32)
                light = sun_color * shadow * phase * powder + ambient * 0.35
                scattered += transmittance * s_int * light
                transmittance *= np.exp(-sigma_e * dt)
                if transmittance < 0.01:
                    break
            color = scattered + bg[py, px] * transmittance
            # aerial perspective（简化：远处混入大气色）
            aerial = np.array([0.35, 0.52, 0.78], dtype=np.float32)
            color = color * (1 - AERIAL_STRENGTH) + aerial * AERIAL_STRENGTH * (1 - transmittance) * 0.5
            img[py, px] = np.clip(color, 0, 1)

    out = Image.fromarray((img ** (1 / 2.2) * 255).astype(np.uint8))
    out.save(out_path)
    print(f'[render] {out_path} {W}x{H} time={time.time()-t_start:.1f}s steps={STEPS}')


def main():
    src = Image.open(SRC).convert('RGB').resize((512, 512), Image.Resampling.LANCZOS)
    arr = np.array(src).astype(np.float32) / 255
    # 云掩膜：亮且低饱和的区域（云比地表亮）；简化用亮度阈值 + 平滑
    lum = arr.mean(axis=2)
    mask = np.clip((lum - 0.34) / 0.4, 0, 1)
    mask = np.array(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255
    # 云顶高度代理：越亮越高（真实应取 HCAI；这里验证管线）
    top = mask * 12.0 + 1.0
    raymarch(mask, top, sun_dir=(0.6, 0.3, 0.75), out_path=os.path.join(OUT_DIR, 'cloud-raymarch.png'))


if __name__ == '__main__':
    main()
