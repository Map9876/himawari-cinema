#!/usr/bin/env python3
"""
L9: 球面投影 — 把 Himawari 全圆盘 L2 场映射到等经纬网格（GOES-R PUG §5.1.2.8）。

数学（简化，忽略地球扁率）：
  卫星位于 (λ0=140.7°E, φ0=0, H=35786km)，地球半径 R=6378km。
  对地表点 (λ, φ)：
    sx = H - R*cos(φ)*cos(λ-λ0)     # 卫星坐标系 z（朝地心）
    sy = -R*cos(φ)*sin(λ-λ0)        # 东西
    sz =  R*sin(φ)                   # 南北
  扫描角：
    x = atan2(sy, sx) / CFAC  + COFF   # 像素列
    y = atan2(sz, sx) / CFAC  + COFF   # 像素行（北为正→图像向上）
  Himawari AHI 全圆盘 5500×5500，CFAC 由分辨率决定（R20=2km → 约 5.6e-5 rad/px）。

输出：等经纬网格 (lat, lon) 上的云顶高度/云掩膜/光学深度，供 L10+ 使用。
"""
import os
import numpy as np
import h5py
from scipy.ndimage import map_coordinates

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L2 = os.path.join(ROOT, 'data', 'l2', 'raw')
OUT = os.path.join(ROOT, 'data', 'l2', 'projected')
os.makedirs(OUT, exist_ok=True)

SAT_LON = 140.7      # Himawari-9 位置（度）
R_EARTH = 6378.0     # km
H_SAT = 35786.0      # km
IMG_SIZE = 5500      # 全圆盘像素
COFF = IMG_SIZE / 2
# 用视场半角反推：全圆盘覆盖约 ±0.151 rad（AHI 全盘约 17.6°）
CFAC = 0.151 / (IMG_SIZE / 2)   # rad/px


def project_to_geographic(src, lat_grid, lon_grid, order=1):
    """把圆盘图 src 按扫描角采样到 (lat, lon) 网格（src 保持原始 5500² 分辨率）"""
    lam = np.deg2rad(lon_grid - SAT_LON)
    phi = np.deg2rad(lat_grid)
    sx = H_SAT - R_EARTH * np.cos(phi) * np.cos(lam)
    sy = -R_EARTH * np.cos(phi) * np.sin(lam)
    sz = R_EARTH * np.sin(phi)
    # 只保留卫星可见且扫描角在圆盘内的点
    valid = sx > 0
    x = np.where(valid, np.arctan2(sy, sx) / CFAC + COFF, -1)
    # 图像 y 向下（北在上），所以取负；但 LiveMarble 用的是 +，因为它的 src 已经转置
    # 这里保持 -，因为我们直接采样 h5py 读出的 [row,col]，row 0 是图像顶部
    y = np.where(valid, np.arctan2(sz, sx) / CFAC + COFF, -1)
    inside = valid & (x >= 0) & (x < IMG_SIZE) & (y >= 0) & (y < IMG_SIZE)
    out = np.zeros(lat_grid.shape, dtype=src.dtype)
    coords = np.array([y[inside], x[inside]])
    out[inside] = map_coordinates(src, coords, order=order, mode='nearest')
    return out, inside


def main():
    # 输出网格：全圆盘范围 60S–60N, 80E–160W → lon 80..200
    lats = np.linspace(-60, 60, 1201).astype(np.float32)
    lons = np.linspace(80, 200, 2401).astype(np.float32)
    lon_grid, lat_grid = np.meshgrid(lons, lats)

    with h5py.File(os.path.join(L2, 'CHGT.nc'), 'r') as f:
        top_raw = f['CldTopHght'][:].astype(np.float32)
        tau_raw = f['CldOptDpth'][:].astype(np.float32)
    with h5py.File(os.path.join(L2, 'CMSK.nc'), 'r') as f:
        mask_raw = f['CloudMaskBinary'][:].astype(np.float32)
        prob_raw = f['CloudProbability'][:].astype(np.float32)

    print('[project] projecting CHGT/CMSK to geographic grid...')
    top, valid = project_to_geographic(top_raw, lat_grid, lon_grid)
    tau, _ = project_to_geographic(tau_raw, lat_grid, lon_grid)
    mask, _ = project_to_geographic(mask_raw, lat_grid, lon_grid, order=0)
    prob, _ = project_to_geographic(prob_raw, lat_grid, lon_grid)

    # 清理 L2 无效填充值（-128 / -999 / 极端负值与 >1 的概率）
    for name, arr in [('top', top), ('tau', tau), ('mask', mask), ('prob', prob)]:
        arr[~np.isfinite(arr)] = 0
        arr[arr < -50] = 0
    top[top > 30000] = 0
    tau[tau > 100] = 0
    mask[mask < 0] = 0
    prob[prob < 0] = 0
    prob[prob > 1] = 0
    # 晴空/无效像素的云顶高度归零，避免后续统计污染
    clear = (mask <= 0) | (prob <= 0.01)
    top[clear] = 0
    tau[clear] = 0

    np.savez_compressed(os.path.join(OUT, 'frame_20251115_0000.npz'),
                        top=top, tau=tau, mask=mask, prob=prob, valid=valid,
                        lat=lats, lon=lons)
    cloudy = valid & (mask > 0) & np.isfinite(top) & (top > 100)
    print(f'[project] saved {top.shape} valid={valid.mean()*100:.1f}% '
          f'cloudy={cloudy.mean()*100:.1f}% top_mean={top[cloudy].mean()/1000:.1f}km')


if __name__ == '__main__': main()
