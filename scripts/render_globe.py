#!/usr/bin/env python3
"""
L10-L14: 球面地球 + 地表/夜光底图 + 云层 + 相机轨迹 + 调色合成。

用 CPU 生成球面射线，从经纬度纹理采样地表/夜光/云，逐像素 raymarching。
输出帧序列到 out/frames/，再用 ffmpeg 编码成视频。

L10: Blue Marble 地表 + Black Marble 夜光（昼/夜混合）
L11: 云层从投影后的 L2 场采样（当前单帧；多帧序列由 make_sequence 扩展）
L12: 相机 keyframe（从太空俯视推近到区域上空）
L13: 高质量 raymarching（可配 STEPS / 分辨率）
L14: 色调映射 + 合成 + 输出 PNG 帧
"""
import os
import sys
import time
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(ROOT, 'out', 'frames')
os.makedirs(OUT, exist_ok=True)

W, H = 1280, 720
STEPS = 64
LIGHT_STEPS = 4
R = 1.0
CLOUD_H = 0.0025   # 云层厚度（相对地球半径，约 16km）
SAT_LON = 140.7

# 纹理（等经纬 2:1）
TEX_DIR = os.path.join(ROOT, 'textures')
DAY_TEX = os.path.join(TEX_DIR, 'blue_marble.jpg')
NIGHT_TEX = os.path.join(TEX_DIR, 'black_marble.jpg')


def load_texture(path, size=(2048, 1024)):
    if not os.path.exists(path):
        return None
    im = Image.open(path).convert('RGB').resize(size, Image.Resampling.LANCZOS)
    return np.array(im).astype(np.float32) / 255.0


def sample_equirect(tex, lon, lat):
    """等经纬纹理采样：lon/lat 单位度"""
    h, w = tex.shape[:2]
    u = (lon + 180) / 360
    v = (90 - lat) / 180
    x = np.clip((u * w).astype(int), 0, w - 1)
    y = np.clip((v * h).astype(int), 0, h - 1)
    return tex[y, x]


def camera_ray(px, py, cam_pos, cam_target, fov=45):
    """从相机位置生成视线方向"""
    forward = cam_target - cam_pos
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    rn = np.linalg.norm(right)
    if rn < 1e-6:
        right = np.cross(forward, [0, 1, 0])
        rn = np.linalg.norm(right)
    right /= rn
    up = np.cross(right, forward)
    ndc_x = (px / W - 0.5) * 2
    ndc_y = (0.5 - py / H) * 2
    d = forward + right * ndc_x * np.tan(np.deg2rad(fov/2)) * (W/H) + up * ndc_y * np.tan(np.deg2rad(fov/2))
    d /= np.linalg.norm(d)
    return d


def ray_sphere(o, d, radius):
    """射线与球求交，返回最近正 t 或 None"""
    b = 2*np.dot(o, d)
    c = np.dot(o, o) - radius*radius
    disc = b*b - 4*c
    if disc < 0: return None
    t = (-b - np.sqrt(disc)) / 2
    return t if t > 0 else None


def eci_to_latlon(p):
    """球面点 → 经纬度"""
    n = p / np.linalg.norm(p)
    lat = np.rad2deg(np.arcsin(n[2]))
    lon = np.rad2deg(np.arctan2(n[1], n[0]))
    return lon, lat


def render_frame(frame_idx, total_frames, cloud_data, day_tex, night_tex, out_path):
    t0 = time.time()
    # L12: 相机轨迹 — 从太空 (0,0,4.5) 推近到 (1.6, 0.3, 1.8)
    k = frame_idx / max(1, total_frames - 1)
    e = 1 - (1-k)**3
    cam_pos = np.array([3.2*(1-e), 2.5*(1-e), 4.5 - 2.7*e])
    cam_target = np.array([0.0, 0.0, 0.0])

    img = np.zeros((H, W, 3), np.float32)
    # 背景：深空
    img[:] = [0.008, 0.012, 0.025]

    top = cloud_data['top'] / 1000.0  # km
    mask = cloud_data['mask']
    prob = cloud_data['prob']
    lats = cloud_data['lat']; lons = cloud_data['lon']

    for py in range(0, H, 2):  # 半分辨率验证，最终改为 1
        for px in range(0, W, 2):
            d = camera_ray(px, py, cam_pos, cam_target)
            t_hit = ray_sphere(cam_pos, d, R)
            if t_hit is None:
                continue
            hit = cam_pos + d*t_hit
            lon, lat = eci_to_latlon(hit)
            # L10: 地表纹理 + 夜光（按太阳方向混合）
            day = sample_equirect(day_tex, lon, lat) if day_tex is not None else np.array([0.1,0.15,0.2])
            night = sample_equirect(night_tex, lon, lat) if night_tex is not None else day*0.1
            sun_dir = np.array([1.0, 0.2, 0.35]); sun_dir /= np.linalg.norm(sun_dir)
            ndl = max(0.0, float(np.dot(hit/R, sun_dir)))
            surface = day*(0.15+0.85*ndl) + night*(1-ndl)*0.6

            # L11: 云层采样（最近邻查投影网格）
            li = int(np.clip((lat - lats[0])/(lats[-1]-lats[0])*(len(lats)-1), 0, len(lats)-1))
            oi = int(np.clip((lon - lons[0])/(lons[-1]-lons[0])*(len(lons)-1), 0, len(lons)-1))
            c = mask[li, oi] * prob[li, oi]
            if c > 0.05:
                # 简化云叠加：用 L8 的散射近似
                top_km = np.clip(top[li,oi], 0, 16)
                alpha = np.clip(c * (0.4 + top_km/20), 0, 0.85)
                cloud_col = np.array([0.92, 0.94, 0.98]) * (0.35+0.65*ndl)
                surface = surface*(1-alpha) + cloud_col*alpha
            # 边缘大气（Fresnel 近似）
            rim = (1 - max(0, float(np.dot(hit/R, -d))))**3
            surface += np.array([0.12, 0.28, 0.55]) * rim * 0.5
            img[py, px] = np.clip(surface, 0, 1)
            if py+1 < H: img[py+1, px] = img[py, px]
            if px+1 < W: img[py, px+1] = img[py, px]
            if py+1 < H and px+1 < W: img[py+1, px+1] = img[py, px]

    # L14: 色调映射（Reinhard + 轻微对比）
    img = img / (1 + img)
    img = np.clip((img - 0.5) * 1.15 + 0.5, 0, 1)
    out = Image.fromarray((img**(1/2.2)*255).astype(np.uint8))
    out.save(out_path)
    print(f'[frame {frame_idx+1}/{total_frames}] {out_path} {time.time()-t0:.1f}s')


def main():
    cloud = np.load(os.path.join(DATA, 'l2', 'projected', 'frame_20251115_0000.npz'))
    day = load_texture(DAY_TEX, (2048, 1024))
    night = load_texture(NIGHT_TEX, (2048, 1024))
    if day is None:
        print('[warn] no blue marble texture, using fallback')
    n_frames = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    for i in range(n_frames):
        render_frame(i, n_frames, cloud, day, night, os.path.join(OUT, f'frame_{i:04d}.png'))


if __name__ == '__main__': main()
