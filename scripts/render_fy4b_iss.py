#!/usr/bin/env python3
"""
空间站舷窗视角 — 直接用 FY-4B 11K 真彩色图作为球面纹理。

这张图本身已经是渲染好的球面（云、夜光、海面、大气边缘都有），
所以不需要再拼 Blue Marble + L2 云场。只做：
1. 把圆盘图按扫描角映射到球面纹理（FY-4B 星下点 105°E）
2. 近地轨道相机，视线掠过地平线
3. 采样球面纹理 + 边缘大气增强
4. 全分辨率 + 超采样抗锯齿

FY-4B 全圆盘真彩色：10992×11912，星下点约 105°E。
"""
import os
import math
import time
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'textures', 'fy4b-disk-gclr.jpg')
OUT = os.path.join(ROOT, 'out', 'frames')
os.makedirs(OUT, exist_ok=True)

W, H = 1920, 1080
SS = 2  # 超采样
R = 1.0
SAT_LON = 105.0  # FY-4B 定点
IMG_W, IMG_H = 10992, 11912


def load_fy4b(size=(4096, 4435)):
    im = Image.open(SRC).convert('RGB')
    print(f'[src] FY4B {im.size} → {size}')
    return np.array(im.resize(size, Image.Resampling.LANCZOS)).astype(np.float32) / 255.0


def sphere_uv_from_point(p):
    """球面点 → FY-4B 全圆盘图像 UV（扫描角公式）"""
    n = p / np.linalg.norm(p)
    lat = np.arcsin(np.clip(n[2], -1, 1))
    lon = np.arctan2(n[1], n[0])
    lam = lon - np.deg2rad(SAT_LON)
    phi = lat
    H_SAT = 35786.0; R_E = 6378.0
    sx = H_SAT - R_E * np.cos(phi) * np.cos(lam)
    sy = -R_E * np.cos(phi) * np.sin(lam)
    sz = R_E * np.sin(phi)
    # FY-4B 圆盘约 ±0.15 rad
    cfac = 0.15 / (IMG_W/2)
    x = np.arctan2(sy, sx) / cfac + IMG_W/2
    y = -np.arctan2(sz, sx) / cfac + IMG_H/2
    return x/IMG_W, y/IMG_H, sx > 0


def sample_disk(tex, u, v):
    h, w = tex.shape[:2]
    x = np.clip(u*w-0.5, 0, w-1); y = np.clip(v*h-0.5, 0, h-1)
    x0 = int(np.floor(x)); y0 = int(np.floor(y))
    fx = x-x0; fy = y-y0
    x0 = min(max(x0,0),w-1); x1 = min(x0+1,w-1)
    y0 = min(max(y0,0),h-1); y1 = min(y0+1,h-1)
    return (tex[y0,x0]*(1-fx)*(1-fy) + tex[y0,x1]*fx*(1-fy) +
            tex[y1,x0]*(1-fx)*fy + tex[y1,x1]*fx*fy)


def ray_sphere(o, d, radius):
    b = 2*np.dot(o,d); c = np.dot(o,o)-radius**2
    disc = b*b-4*c
    if disc < 0: return None
    t = (-b-np.sqrt(disc))/2
    return t if t > 0 else None


def render(frame_idx, n_frames, tex, out_path):
    t0 = time.time()
    lon0 = math.radians(SAT_LON)
    radial = np.array([math.cos(lon0), math.sin(lon0), 0.10]); radial /= np.linalg.norm(radial)
    tangent = np.array([-math.sin(lon0), math.cos(lon0), 0.0]); tangent /= np.linalg.norm(tangent)
    k = frame_idx / max(1, n_frames-1)
    alt = 1.055 + 0.02*k
    cam_pos = radial*alt
    look_down = 0.18 + 0.06*k   # 更向下看 → 地球占满画面下半部
    forward = tangent*(1-look_down) - radial*look_down
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, radial); right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    fov = 50
    tan_half = math.tan(math.radians(fov)/2)

    rw, rh = W*SS, H*SS
    hi = np.zeros((rh, rw, 3), np.float32)
    hi[:] = [0.002, 0.004, 0.012]

    for py in range(rh):
        ndc_y = (0.5-(py+0.5)/rh)*2
        for px in range(rw):
            ndc_x = ((px+0.5)/rw-0.5)*2
            d = forward + right*ndc_x*tan_half*(W/H) + up*ndc_y*tan_half
            d /= np.linalg.norm(d)
            t = ray_sphere(cam_pos, d, R)
            if t is None:
                # 大气辉光
                tc = -np.dot(cam_pos, d)
                if tc > 0:
                    closest = np.linalg.norm(cam_pos + d*tc)
                    if closest > R:
                        # 平滑衰减，避免阈值处出现硬边；越靠近地球越亮
                        g = np.exp(-(closest-R)/(R*0.045))*0.55
                        hi[py,px] = np.array([0.08,0.22,0.52])*g
                continue
            hit = cam_pos + d*t
            u, v, visible = sphere_uv_from_point(hit)
            if not visible:
                continue
            col = sample_disk(tex, u, v)
            # 边缘大气（贴近地平线时增强）
            mu = max(0.0, float(np.dot(hit/R, -d)))
            horizon = (1-mu)**5
            col += np.array([0.06,0.16,0.35])*horizon*0.5
            hi[py,px] = col

    img = hi.reshape(H, SS, W, SS, 3).mean(axis=(1,3))
    img = img/(1+img)
    img = np.clip((img-0.5)*1.08+0.5, 0, 1)
    Image.fromarray((img**(1/2.2)*255).astype(np.uint8)).save(out_path)
    print(f'[FY4B ISS {frame_idx+1}/{n_frames}] {out_path} {W}x{H} SS={SS} {time.time()-t0:.1f}s')


def main():
    tex = load_fy4b((4096, 4435))
    n = int(__import__('sys').argv[1]) if len(__import__('sys').argv)>1 else 1
    for i in range(n):
        render(i, n, tex, os.path.join(OUT, f'fy4b_iss_{i:04d}.png'))


if __name__ == '__main__': main()
