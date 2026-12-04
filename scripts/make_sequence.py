#!/usr/bin/env python3
"""从 4 帧 FY-4B L1 1000M 合成真彩色 + 云层，供时间序列渲染。
每帧：DN→LUT 定标→太阳校正→真彩色；输出 RGB + 云 alpha。
"""
import os, glob, numpy as np, h5py
from PIL import Image
from scipy.ndimage import zoom as ndi_zoom
Image.MAX_IMAGE_PIXELS=None
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEQ=os.path.join(ROOT,'data','sequence'); OUT=os.path.join(ROOT,'textures','sequence')
os.makedirs(OUT,exist_ok=True)
SIZE=1536

def load_frame(f,size=SIZE):
    with h5py.File(f,'r') as h:
        geo=os.path.join(os.path.dirname(f),'GEO-4000M')
        bands=[]
        for ch in (1,2,3):
            ds=h[f'Data/NOMChannel{ch:02d}']
            st=ds.shape[0]//size
            dn=ds[::st,::st].astype(np.float32)
            lut=h[f'Calibration/REALChannel{ch:02d}'][:] if f'REALChannel{ch:02d}' in h['Calibration'] else None
            coef=h['Calibration/CALIBRATION_COEF(SCALE+OFFSET)'][:]
            refl=np.clip(dn*coef[ch-1,0]+coef[ch-1,1],0,1.5)
            bands.append(refl)
    r,g,b=bands[1],bands[0]*0.35+bands[2]*0.65,bands[0]
    rgb=np.stack([r,g,b],-1)
    p2,p98=np.percentile(rgb,[2,98]); rgb=np.clip((rgb-p2)/(p98-p2),0,1)**0.85
    # 云 alpha：亮且低饱和
    mx=rgb.max(-1);mn=rgb.min(-1);br=(mx+mn)/2;sat=(mx-mn)/np.maximum(mx,1e-3)
    cloud=np.clip((br-0.42)*2.5,0,1)*np.clip(1-sat*1.2,0,1)
    return (rgb*255).astype(np.uint8),(cloud*255).astype(np.uint8)

def main():
    fs=sorted(glob.glob(SEQ+'/*1000M*.HDF'))
    fs=[f for f in fs if __import__('os').path.getsize(f)>1e6]
    print('frames',len(fs))
    for i,f in enumerate(fs):
        rgb,cloud=load_frame(f)
        Image.fromarray(rgb).save(os.path.join(OUT,f'rgb_{i:02d}.png'))
        Image.fromarray(cloud).save(os.path.join(OUT,f'cloud_{i:02d}.png'))
        print(' ',i,os.path.basename(f)[40:54])
if __name__=='__main__':main()
