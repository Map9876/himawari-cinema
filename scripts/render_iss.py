#!/usr/bin/env python3
"""
空间站舷窗视角：相机在近地轨道 (1.08R ≈ 510km)，视线掠过地平线。
地球曲面占满画面下半部、一部分在画面外；上半部是大气辉光与太空。

构图：
  - 相机位置：地表上方 500km
  - 视线方向：接近水平，略向下 8-15°（看向地平线）
  - 地球边缘（地平线）在画面上部 1/3
  - 右侧为太阳方向，产生晨昏线

全分辨率渲染 + 4x 超采样抗锯齿（可选），大气散射近似。
"""
import os
import sys
import time
import math
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(ROOT, 'out', 'frames')
os.makedirs(OUT, exist_ok=True)

W, H = 960, 540
SS = 1  # 2x2 超采样（先渲染 3840×2160 再降采样，消除锯齿）
R = 1.0
SAT_LON = 140.7
TEX_DIR = os.path.join(ROOT, 'textures')


def load_tex(name, size=(4096, 2048)):
    p = os.path.join(TEX_DIR, name)
    if not os.path.exists(p): return None
    return np.array(Image.open(p).convert('RGB').resize(size, Image.Resampling.LANCZOS)).astype(np.float32)/255


def sample(tex, lon, lat):
    h, w = tex.shape[:2]
    u = (lon+180)/360*w - 0.5
    v = (90-lat)/180*h - 0.5
    x0 = int(np.floor(u)); y0 = int(np.floor(v))
    fx = u-x0; fy = v-y0
    x0 = np.clip(x0,0,w-1); x1 = np.clip(x0+1,0,w-1)
    y0 = np.clip(y0,0,h-1); y1 = np.clip(y0+1,0,h-1)
    return (tex[y0,x0]*(1-fx)*(1-fy) + tex[y0,x1]*fx*(1-fy) +
            tex[y1,x0]*(1-fx)*fy + tex[y1,x1]*fx*fy)


def ray_sphere(o, d, radius):
    b = 2*np.dot(o,d); c = np.dot(o,o)-radius*radius
    disc = b*b-4*c
    if disc < 0: return None
    t = (-b-np.sqrt(disc))/2
    return t if t > 0 else None


def eci_to_latlon(p):
    n = p/np.linalg.norm(p)
    return np.rad2deg(np.arctan2(n[1],n[0])), np.rad2deg(np.arcsin(np.clip(n[2],-1,1)))


def render_iss(frame_idx, n_frames, cloud, day_tex, night_tex, out_path):
    t0 = time.time()
    # 近地轨道相机，对准 140°E
    lon0 = math.radians(SAT_LON)
    radial = np.array([math.cos(lon0), math.sin(lon0), 0.12])
    radial /= np.linalg.norm(radial)
    # 轨道切向（向东偏北），视线沿切向略向下
    tangent = np.array([-math.sin(lon0), math.cos(lon0), 0.0])
    tangent /= np.linalg.norm(tangent)
    k = frame_idx/max(1,n_frames-1)
    altitude = 1.06 + 0.02*k   # 缓慢升高 1.06R → 1.08R
    cam_pos = radial * altitude

    # 视线：切向 + 向下分量（看向地平线下方）
    look_down = 0.10 + 0.06*k
    forward = tangent*(1-look_down) - radial*look_down
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, radial); right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    fov = 52

    sun_dir = np.array([0.8, 0.35, 0.4]); sun_dir /= np.linalg.norm(sun_dir)

    # 超采样渲染
    rw, rh = W*SS, H*SS
    img_hi = np.zeros((rh, rw, 3), np.float32)
    img_hi[:] = [0.002, 0.004, 0.012]  # 太空

    lat_arr = cloud['lat']; lon_arr = cloud['lon']
    mask = cloud['mask']; prob = cloud['prob']; top = cloud['top']

    tan_half = math.tan(math.radians(fov)/2)
    for py in range(rh):
        ndc_y = (0.5 - (py+0.5)/rh)*2
        for px in range(rw):
            ndc_x = ((px+0.5)/rw - 0.5)*2
            d = forward + right*ndc_x*tan_half*(W/H) + up*ndc_y*tan_half
            d /= np.linalg.norm(d)
            t_hit = ray_sphere(cam_pos, d, R)

            if t_hit is not None:
                hit = cam_pos + d*t_hit
                lon, lat = eci_to_latlon(hit)
                n = hit/R
                ndl = max(0.0, float(np.dot(n, sun_dir)))
                day = sample(day_tex, lon, lat) if day_tex is not None else np.array([0.08,0.12,0.18])
                night = sample(night_tex, lon, lat) if night_tex is not None else day*0.05
                surface = day*(0.08+0.72*ndl) + night*(1-ndl)*0.9

                # 云（双线性）
                fy = np.clip((lat-lat_arr[0])/(lat_arr[-1]-lat_arr[0])*(len(lat_arr)-1), 0, len(lat_arr)-1.001)
                fx = np.clip((lon-lon_arr[0])/(lon_arr[-1]-lon_arr[0])*(len(lon_arr)-1), 0, len(lon_arr)-1.001)
                i0,j0 = int(fy),int(fx)
                wy,wx = fy-i0, fx-j0
                c = 0.0
                for dy in (0,1):
                    for dx in (0,1):
                        c += mask[i0+dy,j0+dx]*prob[i0+dy,j0+dx]*((wy if dy else 1-wy)*(wx if dx else 1-wx))
                if c > 0.12:
                    # 只对强云区叠加，保留地表细节；厚云更白更不透明
                    alpha = np.clip((c-0.12)*0.75, 0, 0.72)
                    cloud_col = np.array([0.93,0.95,0.99])*(0.35+0.65*ndl)
                    surface = surface*(1-alpha) + cloud_col*alpha

                # 大气：近地平线处散射增强
                mu = max(0.0, float(np.dot(n, -d)))
                horizon = (1-mu)**4
                surface += np.array([0.15,0.35,0.7])*horizon*0.45
                img_hi[py,px] = surface
            else:
                # 太空中的大气辉光（射线擦过地球边缘）
                # 必须排除朝外的射线（最近点在相机后方 / 远离地球）
                t_close = -np.dot(cam_pos, d)
                if t_close > 0:
                    closest = np.linalg.norm(cam_pos + d*t_close)
                    if R < closest < R*1.12:
                        glow = np.exp(-(closest-R)/(R*0.03))*0.6
                        img_hi[py,px] = np.array([0.1,0.3,0.7])*glow

    # 降采样抗锯齿（box filter）
    img = img_hi.reshape(H, SS, W, SS, 3).mean(axis=(1,3))
    # L14 色调映射
    img = img/(1+img)
    img = np.clip((img-0.5)*1.12+0.5, 0, 1)
    Image.fromarray((img**(1/2.2)*255).astype(np.uint8)).save(out_path)
    print(f'[ISS frame {frame_idx+1}/{n_frames}] {out_path} {W}x{H} SS={SS} {time.time()-t0:.1f}s')


def main():
    cloud = np.load(os.path.join(DATA,'l2','projected','frame_20251115_0000.npz'))
    day = load_tex('blue_marble.jpg')
    night = load_tex('black_marble.jpg')
    n = int(sys.argv[1]) if len(sys.argv)>1 else 1
    for i in range(n):
        render_iss(i, n, cloud, day, night, os.path.join(OUT, f'iss_{i:04d}.png'))


if __name__ == '__main__': main()
