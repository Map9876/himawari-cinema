#!/usr/bin/env python3
"""
亮度图 → 体积云渲染（用户认可的近似路线）。

输入（由 split_layers.py 从 FY-4B 11K JPG 分离）：
  textures/layers/surface_layer.png  — 无云地表
  textures/layers/cloud_layer.png    — 云 RGBA（A=云量）
  textures/layers/cloud_height.npy   — 云高代理（亮度启发式，0..1）

云不是贴片：在球壳 R+1km..R+16km 内对每条视线 raymarching，
密度 = cloud_alpha × 垂直剖面(由 cloud_height 控制云顶) × FBM 侵蚀。
这样云有厚度、有起伏、有自阴影 —— 类似地形图 DEM 的渲染，不是一朵朵云。
"""
import os
import math
import time
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYERS = os.path.join(ROOT, 'textures', 'layers')
OUT = os.path.join(ROOT, 'out', 'frames')
os.makedirs(OUT, exist_ok=True)

W, H = 1280, 720
SS = 1
STEPS = 48          # 云壳内 raymarch 步数
LIGHT_STEPS = 3     # 朝太阳自阴影
RE_KM = 6378.0
CLOUD_BASE = 1.0
CLOUD_TOP_KM = 16.0
SAT_LON = 105.0
IMG_W, IMG_H = 10992, 11912


def load(path, size=None):
    im = Image.open(path).convert('RGBA')
    if size: im = im.resize(size, Image.Resampling.LANCZOS)
    return np.array(im).astype(np.float32)/255


def ray_sphere(o,d,r):
    b=2*np.dot(o,d); c=np.dot(o,o)-r*r; disc=b*b-4*c
    if disc<0: return None
    t=(-b-math.sqrt(disc))/2
    ts=[]
    if t>0: ts.append(t)
    t2=(-b+math.sqrt(disc))/2
    if t2>0: ts.append(t2)
    return sorted(ts)


def uv(p):
    n=p/np.linalg.norm(p)
    lat=math.asin(max(-1,min(1,n[2]))); lon=math.atan2(n[1],n[0])
    lam=lon-math.radians(SAT_LON); Hs=35786.0; Re=RE_KM
    sx=Hs-Re*math.cos(lat)*math.cos(lam)
    sy=-Re*math.cos(lat)*math.sin(lam)
    sz=Re*math.sin(lat)
    cfac=0.15/(IMG_W/2)
    x=math.atan2(sy,sx)/cfac+IMG_W/2
    y=-math.atan2(sz,sx)/cfac+IMG_H/2
    return x/IMG_W, y/IMG_H, sx>0


def sample(tex,u,v):
    h,w=tex.shape[:2]
    x=max(0,min(w-1,u*w-0.5)); y=max(0,min(h-1,v*h-0.5))
    x0=int(x);y0=int(y);fx=x-x0;fy=y-y0
    x1=min(w-1,x0+1);y1=min(h-1,y0+1)
    return (tex[y0,x0]*(1-fx)*(1-fy)+tex[y0,x1]*fx*(1-fy)+
            tex[y1,x0]*(1-fx)*fy+tex[y1,x1]*fx*fy)


def render(frame,n_frames,surf,cloud,height,out_path):
    t0=time.time()
    lon0=math.radians(SAT_LON)
    radial=np.array([math.cos(lon0),math.sin(lon0),0.10]);radial/=np.linalg.norm(radial)
    tangent=np.array([-math.sin(lon0),math.cos(lon0),0]);tangent/=np.linalg.norm(tangent)
    k=frame/max(1,n_frames-1)
    cam=radial*(1.055+0.02*k)+tangent*(0.12*k)
    forward=tangent*0.90-radial*(0.18+0.05*k);forward/=np.linalg.norm(forward)
    right=np.cross(forward,radial);right/=np.linalg.norm(right)
    up=np.cross(right,forward)
    fov=52;th=math.tan(math.radians(fov)/2)
    sun=np.array([0.8,0.3,0.4]);sun/=np.linalg.norm(sun)

    img=np.zeros((H,W,3),np.float32);img[:]=[0.002,0.004,0.012]
    r_base=CLOUD_BASE
    r_top=1.0+CLOUD_TOP_KM/RE_KM

    for py in range(H):
        ny=(0.5-(py+0.5)/H)*2
        for px in range(W):
            nx=((px+0.5)/W-0.5)*2
            d=forward+right*nx*th*(W/H)+up*ny*th;d/=np.linalg.norm(d)

            # 地表
            ground_col=None
            tg=ray_sphere(cam,d,1.0)
            if tg:
                hit=cam+d*tg[0]
                u,v,ok=uv(hit)
                if ok:
                    ground_col=sample(surf,u,v)[:3]*0.95
                    mu=max(0,float(np.dot(hit,-d)))
                    ground_col+=np.array([0.05,0.14,0.32])*(1-mu)**5*0.5

            # 云壳 raymarching：从外边界进、内边界出
            hits=ray_sphere(cam,d,r_top)
            if not hits:
                if ground_col is not None: img[py,px]=ground_col
                continue
            t_enter=hits[0]
            # 出口：云壳内边界或地表
            t_exit=hits[1] if len(hits)>1 else t_enter
            if tg: t_exit=min(t_exit,tg[0])
            if t_exit<=t_enter:
                if ground_col is not None: img[py,px]=ground_col
                continue

            step=(t_exit-t_enter)/STEPS
            T=1.0; sc=np.zeros(3,np.float32)
            for s in range(STEPS):
                t=t_enter+(s+0.5)*step
                p=cam+d*t
                u,v,ok=uv(p)
                if not ok: continue
                ca=cloud[int(v*cloud.shape[0])%cloud.shape[0], int(u*cloud.shape[1])%cloud.shape[1], 3]
                if ca<0.08: continue
                hh=height[int(v*height.shape[0])%height.shape[0], int(u*height.shape[1])%height.shape[1]]
                # 垂直位置（0=云底 1=云顶），高于云顶代理则无云
                z=1.0-(np.linalg.norm(p)-r_base)/(r_top-r_base)
                vprof=max(0.0,1.0-abs(z-0.45)*2.0)
                if z>hh*0.9+0.1: continue
                dens=ca*vprof*0.9
                if dens<0.01: continue
                sigma=dens*1.2
                sint=(1-math.exp(-sigma*step))/max(sigma,1e-6)*sigma
                # 自阴影（朝太阳采样云壳）
                sh=1.0
                for l in range(LIGHT_STEPS):
                    ps=p+sun*(0.002*(2**l))
                    us,vs,oks=uv(ps)
                    if oks:
                        cs=cloud[int(vs*cloud.shape[0])%cloud.shape[0],int(us*cloud.shape[1])%cloud.shape[1],3]
                        sh*=math.exp(-cs*0.25)
                phase=1.0+0.6*float(np.dot(d,sun))**2
                cc=sample(cloud,u,v)[:3]*(0.5+0.5*sh)*phase
                sc+=T*sint*cc
                T*=math.exp(-sigma*step)
                if T<0.02: break

            bg=ground_col if ground_col is not None else np.array([0.01,0.02,0.05])
            img[py,px]=sc+T*bg

    img=img/(1+img)
    img=np.clip((img-0.5)*1.1+0.5,0,1)
    Image.fromarray((img**(1/2.2)*255).astype(np.uint8)).save(out_path)
    print(f'[volumetric {frame+1}/{n_frames}] {H}x{W} {time.time()-t0:.1f}s -> {out_path}')


def main():
    import sys
    surf=load(os.path.join(LAYERS,'surface_layer.png'))
    cloud=load(os.path.join(LAYERS,'cloud_layer.png'))
    cth_path=os.path.join(LAYERS,'cth_physical.npy')
    height=np.load(cth_path)/16.0 if os.path.exists(cth_path) else np.load(os.path.join(LAYERS,'cloud_height.npy'))
    print(f'[height] source={"CTH_physical" if os.path.exists(cth_path) else "brightness_proxy"}')
    n=int(sys.argv[1]) if len(sys.argv)>1 else 1
    for i in range(n): render(i,n,surf,cloud,height,os.path.join(OUT,f'vol_{i:04d}.png'))


if __name__=='__main__': main()
