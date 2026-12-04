#!/usr/bin/env python3
"""
从 FY-4B AGRI L1 原始通道合成真彩色（不依赖 NSMC 的成品 JPG）。

通道：B01=0.47um(蓝), B02=0.65um(红), B03=0.825um(近红外→绿近似)
定标：DN × slope + intercept → 反射率；再除以 cos(太阳天顶角) 做太阳校正。
真实真彩色算法更复杂（需 Rayleigh 校正、大气订正），这里用标准近似。

输出：
  out/truecolor_l1.png         — 从 L1 合成的全圆盘真彩色
  out/truecolor_compare.png    — 与 NSMC 成品 JPG 对比
"""
import os
import glob
import numpy as np
import h5py
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L1 = os.path.join(ROOT, 'data', 'l1')
OUT = os.path.join(ROOT, 'out')
os.makedirs(OUT, exist_ok=True)


def find(pattern):
    hits = glob.glob(os.path.join(L1, pattern))
    if not hits: raise FileNotFoundError(pattern)
    return hits[0]


def load_channel_subset(fdi_path, ch, size=2048):
    """从 10992² 通道中降采样读取（取 stride 避免全量加载 121M 元素）"""
    with h5py.File(fdi_path, 'r') as h:
        ds = h[f'Data/NOMChannel{ch:02d}']
        stride = ds.shape[0] // size
        a = ds[::stride, ::stride].astype(np.float32)
    return a


def load_cal_lut(fdi_path, ch):
    """FY-4B 定标：CALIBRATION_COEF(SCALE+OFFSET) 3×2，每行 (slope, offset)"""
    with h5py.File(fdi_path, 'r') as h:
        coef = h['Calibration/CALIBRATION_COEF(SCALE+OFFSET)'][:]
        return float(coef[ch-1, 0]), float(coef[ch-1, 1])


def load_sun_zenith(geo_path, size=2048):
    with h5py.File(geo_path, 'r') as h:
        ds = h['Navigation/NOMSunZenith']
        stride = ds.shape[0] // size
        return ds[::stride, ::stride].astype(np.float32)


def main():
    fdi = find('*1000M*.HDF')
    geo = find('*GEO*.HDF')
    print(f'[L1] {os.path.basename(fdi)}')

    size = 2048
    bands = []
    for ch in (1, 2, 3):
        a = load_channel_subset(fdi, ch, size)
        slope, offset = load_cal_lut(fdi, ch)
        refl = np.clip(a*slope + offset, 0, 1.5)
        bands.append(refl)
        print(f'  CH{ch}: DN mean={a.mean():.0f} refl mean={refl.mean():.3f} max={refl.max():.3f}')

    sun_z = load_sun_zenith(geo, size)
    # GEO 是 2748²，FDI 降采样后可能尺寸略有不同，对齐
    if sun_z.shape != bands[0].shape:
        from scipy.ndimage import zoom as ndi_zoom
        scale = bands[0].shape[0] / sun_z.shape[0]
        sun_z = ndi_zoom(sun_z, (scale, scale), order=1)
        sun_z = sun_z[:bands[0].shape[0], :bands[0].shape[1]]
    cos_sun = np.clip(np.cos(np.deg2rad(sun_z)), 0.15, 1.0)
    # 太阳校正 + 简单白平衡
    r = bands[1] / cos_sun  # 0.65um 红
    g = bands[2] / cos_sun  # 0.825um 近红外作绿近似
    b = bands[0] / cos_sun  # 0.47um 蓝

    # EUMETSAT 风格的真彩色近似：R=0.65, G=0.47*0.3+0.825*0.7, B=0.47
    green = 0.35*b + 0.65*g
    rgb = np.stack([r, green, b], axis=-1)
    # 归一化 + gamma
    p2, p98 = np.percentile(rgb, [2, 98])
    rgb = np.clip((rgb-p2)/(p98-p2), 0, 1)
    rgb = rgb**0.85

    out = Image.fromarray((rgb*255).astype(np.uint8))
    path = os.path.join(OUT, 'truecolor_l1.png')
    out.save(path)
    print(f'[out] {path} {out.size}')
    out.resize((600,600), Image.Resampling.LANCZOS).save(os.path.join(OUT, 'truecolor_l1_preview.png'))


if __name__ == '__main__': main()
