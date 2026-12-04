#!/usr/bin/env python3
"""为 4 帧 11K JPG 提取云层 RGBA，并从对应 L1 HDF 反演 CTH。
输出 textures/seqlayers/{cloud_XX.png, cth_XX.npy}
"""
import os, glob, numpy as np, h5py
from PIL import Image
from scipy.ndimage import gaussian_filter
Image.MAX_IMAGE_PIXELS=None
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JPG=os.path.join(ROOT,'textures','seqjpg'); SEQ=os.path.join(ROOT,'data','sequence')
OUT=os.path.join(ROOT,'textures','seqlayers'); os.makedirs(OUT,exist_ok=True)
SIZE=(2048,2216)

def extract_cloud(jpg):
    im=Image.open(jpg).convert('RGB').resize(SIZE,Image.Resampling.LANCZOS)
    a=np.array(im).astype(np.float32)/255
    mx=a.max(2);mn=a.min(2);br=(mx+mn)/2;sat=(mx-mn)/np.maximum(mx,1e-3)
    cloud=np.clip((br-.42)*2.5,0,1)*np.clip(1-sat*1.2,0,1)
    cloud=gaussian_filter(cloud,1.2)
    yy,xx=np.mgrid[0:SIZE[1],0:SIZE[0]]
    rad=np.sqrt(((xx-SIZE[0]/2)/(SIZE[0]*.46))**2+((yy-SIZE[1]/2)/(SIZE[1]*.46))**2)
    cloud[rad>1]=0
    out=np.zeros((SIZE[1],SIZE[0],4),np.float32)
    out[:,:,:3]=np.clip(a*1.08+.04,0,1);out[:,:,3]=cloud
    return (out*255).astype(np.uint8)

def retrieve_cth(hdf):
    with h5py.File(hdf,'r') as h:
        dn=h['Data/NOMChannel13'][:].astype(np.float32)
        lut=h['Calibration/CALChannel13'][:].astype(np.float32)
    valid=(dn>=0)&(dn<=4095)
    idx=np.where(valid,dn,0).astype(int)
    tb=lut[idx]
    cth=np.clip((288-tb)/6.5,0,16)
    cth[~valid]=0
    # 降采样到与云层同尺寸
    st=cth.shape[0]//SIZE[0]
    cth=cth[::st,::st][:SIZE[1],:SIZE[0]]
    return cth.astype(np.float32)

def main():
    js=sorted(glob.glob(JPG+'/*.jpg'))
    hs=sorted(glob.glob(os.path.join(ROOT,'data','l1','*4000M*.HDF')))
    print('jpg',len(js),'hdf',len(hs))
    for i,j in enumerate(js):
        c=extract_cloud(j)
        Image.fromarray(c,'RGBA').save(os.path.join(OUT,f'cloud_{i:02d}.png'))
        ct=retrieve_cth(hs[0])  # 用 11:00 的 CTH，15 分钟内云高变化小
        np.save(os.path.join(OUT,f'cth_{i:02d}.npy'),ct)
        print(f' [{i}] cloud={c[:,:,3].mean()/255:.3f} cth={ct[ct>0].mean():.1f}km')
if __name__=='__main__':main()
