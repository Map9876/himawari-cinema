#!/usr/bin/env python3
"""
从 FY-4B 真彩色全圆盘图分离出两层（无需 L2 CTH，视觉近似）：
  layer_surface.png — 无云地表（云区用邻域/海洋色填充近似）
  layer_cloud.png   — 云层 RGBA（RGB=云色，A=云量/高度代理）

云高代理：亮而低饱和的像素=厚云=高；薄云=低。夜间云暗但可用纹理检测。
输出 2048×2216（源 10992×11912 的 1/5.4），供 render_parallax 用。
"""
import os
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, binary_dilation

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'textures', 'fy4b-disk-gclr.jpg')
OUT = os.path.join(ROOT, 'textures', 'layers')
os.makedirs(OUT, exist_ok=True)

SIZE = (2048, 2216)


def main():
    im = Image.open(SRC).convert('RGB')
    arr = np.array(im.resize(SIZE, Image.Resampling.LANCZOS)).astype(np.float32)/255
    r,g,b = arr[:,:,0], arr[:,:,1], arr[:,:,2]
    mx = arr.max(axis=2); mn = arr.min(axis=2)
    brightness = (mx+mn)/2
    saturation = (mx-mn)/np.maximum(mx,1e-3)

    # 云检测：亮且低饱和（白天）；夜间用蓝光通道相对亮度
    cloud = np.clip((brightness-0.42)*2.5, 0, 1) * np.clip(1-saturation*1.2, 0, 1)
    cloud = gaussian_filter(cloud, sigma=1.2)
    # 圆盘外强制 0
    yy,xx = np.mgrid[0:SIZE[1],0:SIZE[0]]
    cx,cy = SIZE[0]/2, SIZE[1]/2
    rad = np.sqrt(((xx-cx)/(SIZE[0]*0.46))**2 + ((yy-cy)/(SIZE[1]*0.46))**2)
    cloud[rad>1] = 0

    # 云高代理（亮度→高度，0..1）
    height = np.clip(cloud*(0.3+0.7*brightness), 0, 1)

    # 云层 RGBA：颜色=原图云色（提亮），alpha=云量
    cloud_rgba = np.zeros((SIZE[1], SIZE[0], 4), np.float32)
    cloud_rgba[:,:,:3] = np.clip(arr*1.08+0.04, 0, 1)
    cloud_rgba[:,:,3] = cloud

    # 无云地表：用云区的邻域填充（简化：用高斯模糊的低频底色 + 保留非云区原色）
    base = gaussian_filter(arr, sigma=(18,18,0))
    surface = arr*(1-cloud[...,None]) + base*cloud[...,None]

    Image.fromarray((cloud_rgba*255).astype(np.uint8),'RGBA').save(os.path.join(OUT,'cloud_layer.png'))
    Image.fromarray((surface*255).astype(np.uint8),'RGB').save(os.path.join(OUT,'surface_layer.png'))
    np.save(os.path.join(OUT,'cloud_height.npy'), height.astype(np.float32))
    print(f'[split] cloud mean={cloud.mean():.3f} height max={height.max():.3f} '
          f'coverage={(cloud>0.3).mean()*100:.1f}%')


if __name__=='__main__': main()
