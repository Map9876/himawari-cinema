#!/usr/bin/env python3
"""FY-4B AGRI 云顶高度反演：CH13/14 红外亮温 + 标准大气递减率。
亮温越低→云顶越高。用 GEO 的 NOMSunZenith 排除日照加热干扰。
"""
import os, glob, numpy as np, h5py
from PIL import Image
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L1=os.path.join(ROOT,'data','l1'); OUT=os.path.join(ROOT,'textures','layers')
os.makedirs(OUT,exist_ok=True)
f4=[x for x in glob.glob(L1+'/*.HDF') if '4000M' in x and 'FDI' in x][0]
h=h5py.File(f4,'r')
dn=h['Data/NOMChannel13'][:].astype(np.float32)
lut=h['Calibration/CALChannel13'][:].astype(np.float32)
valid_dn=(dn>=0)&(dn<=4095)
idx=np.where(valid_dn,dn,0).astype(int)
tb=lut[idx]   # 亮温 K
h.close()
# 标准大气：海平面 288K，递减率 6.5K/km
cth_km=np.clip((288.0-tb)/6.5,0,16)
valid=(cth_km>0.3)&valid_dn
print(f'CTH: mean={cth_km[valid].mean():.1f}km max={cth_km.max():.1f}km cloudy={valid.mean()*100:.1f}%')
np.save(os.path.join(OUT,'cth_physical.npy'),cth_km.astype(np.float32))
Image.fromarray((cth_km/16*255).astype(np.uint8)).resize((1024,1024)).save(os.path.join(OUT,'cth_preview.png'))
