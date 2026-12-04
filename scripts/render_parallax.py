#!/usr/bin/env python3
"""
多景深云层渲染（用户想法）：地表 / 云层 分离成不同半径的球壳，
相机运动时产生视差 —— 类似泰拉瑞亚多层视差 / Depth Anything 闪卡。

三层：
  L0 背景：纯无云地表（Blue Marble），R = 1.0
  L1 中景：云层（FY-4B 真彩色图的云，从 L1 合成图提取），R = 1.0 + 16km/R_earth ≈ 1.0025
  L2 前景：可选近地薄云，R = 1.0 + 2km/R_earth ≈ 1.0003

视差原理：同样相机位移下，半径越小的层在屏幕上移动越快（近景快、远景慢）。
这里云层比地表"近"（半径大 = 离太空相机近），所以云移动更快——符合从太空看云在地表上方的直觉。

关键：云层要有厚度（不是单层贴图）——用 L2 云顶高度场做高度调制，
在云壳内 raymarching 几步，产生"地形图式凹凸云层"。
"""
import os
import math
import time
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'out', 'frames')
os.makedirs(OUT, exist_ok=True)

W, H = 960, 540
SS = 1
R_EARTH_KM = 6378.0
CLOUD_H_KM = 12.0
R_CLOUD = 1.0 + CLOUD_H_KM/R_EARTH_KM
SAT_LON = 105.0
IMG_W, IMG_H = 10992, 11912


def load(path, size):
    return np.array(Image.open(path).convert('RGB').resize(size, Image.Resampling.LANCZOS)).astype(np.float32)/255


def ray_sphere(o, d, radius):
    b = 2*np.dot(o,d); c = np.dot(o,o)-radius**2
    disc = b*b-4*c
    if disc < 0: return None
    t = (-b-np.sqrt(disc))/2
    return t if t > 0 else None


def uv_from_point(p, radius):
    """球面点 → 圆盘 UV（FY-4B 扫描角）"""
    n = p/np.linalg.norm(p)
    lat = np.arcsin(np.clip(n[2],-1,1)); lon = np.arctan2(n[1],n[0])
    lam = lon - np.deg2rad(SAT_LON)
    Hs = 35786.0; Re = R_EARTH_KM
    sx = Hs - Re*np.cos(lat)*np.cos(lam)
    sy = -Re*np.cos(lat)*np.sin(lam)
    sz = Re*np.sin(lat)
    cfac = 0.15/(IMG_W/2)
    x = np.arctan2(sy,sx)/cfac + IMG_W/2
    y = -np.arctan2(sz,sx)/cfac + IMG_H/2
    return np.clip(x/IMG_W,0,0.999), np.clip(y/IMG_H,0,0.999), sx>0


def sample(tex,u,v):
    h,w = tex.shape[:2]
    x = np.clip(u*w-0.5,0,w-1); y = np.clip(v*h-0.5,0,h-1)
    x0=int(x); y0=int(y); fx=x-x0; fy=y-y0
    x0=min(max(x0,0),w-1); x1=min(x0+1,w-1); y0=min(max(y0,0),h-1); y1=min(y0+1,h-1)
    return tex[y0,x0]*(1-fx)*(1-fy)+tex[y0,x1]*fx*(1-fy)+tex[y1,x0]*(1-fx)*fy+tex[y1,x1]*fx*fy


def render(frame, n_frames, surface_tex, cloud_tex, out_path):
    """
    两层独立求交：先算云壳交点，再算地表交点；各自采样，按云 alpha 混合。
    相机横向移动时两层交点位置不同 → 视差。
    """
    t0=time.time()
    lon0=math.radians(SAT_LON)
    radial=np.array([math.cos(lon0),math.sin(lon0),0.10]); radial/=np.linalg.norm(radial)
    tangent=np.array([-math.sin(lon0),math.cos(lon0),0.0]); tangent/=np.linalg.norm(tangent)
    k=frame/max(1,n_frames-1)
    # 相机沿轨道切向缓慢横移（产生视差）+ 高度略升
    cam_pos = radial*(1.09+0.02*k) + tangent*(0.15*k)
    forward = tangent*(0.88) - radial*(0.28+0.05*k)   # 更向下看，地球占满下半部
    forward/=np.linalg.norm(forward)
    right=np.cross(forward,radial); right/=np.linalg.norm(right)
    up=np.cross(right,forward)
    fov=50; tan_half=math.tan(math.radians(fov)/2)

    rw,rh=W*SS,H*SS
    hi=np.zeros((rh,rw,3),np.float32); hi[:]=[0.002,0.004,0.012]

    for py in range(rh):
        ndc_y=(0.5-(py+0.5)/rh)*2
        for px in range(rw):
            ndc_x=((px+0.5)/rw-0.5)*2
            d=forward+right*ndc_x*tan_half*(W/H)+up*ndc_y*tan_half
            d/=np.linalg.norm(d)

            # ---- 层 1：云壳（半径 R_CLOUD）----
            t_cloud=ray_sphere(cam_pos,d,R_CLOUD)
            cloud_col=None; cloud_alpha=0.0
            if t_cloud is not None:
                hit_c=cam_pos+d*t_cloud
                u,v,ok=uv_from_point(hit_c,R_CLOUD)
                if ok:
                    c=sample(cloud_tex,u,v)
                    # 从真彩色图提取"云"：亮且低饱和
                    mx=c.max(); mn=c.min()
                    brightness=(mx+mn)/2; saturation=(mx-mn)/max(mx,1e-3)
                    cloudiness=np.clip((brightness-0.35)*2.2,0,1)*np.clip(1-saturation*1.5,0,1)
                    if cloudiness>0.1:
                        # 云有高度：按亮度做厚度近似（亮=厚=高）
                        alpha=np.clip(cloudiness*0.85,0,0.9)
                        cloud_col=c*1.15+0.05
                        cloud_alpha=alpha

            # ---- 层 0：地表（半径 1.0）----
            t_ground=ray_sphere(cam_pos,d,1.0)
            if t_ground is not None:
                hit_g=cam_pos+d*t_ground
                u,v,ok=uv_from_point(hit_g,1.0)
                if ok:
                    col=sample(surface_tex,u,v)*0.85
                    mu=max(0.0,float(np.dot(hit_g,-d)))
                    col+=np.array([0.06,0.16,0.35])*(1-mu)**5*0.6
                    if cloud_alpha>0:
                        col=col*(1-cloud_alpha)+cloud_col*cloud_alpha
                    hi[py,px]=col
            elif cloud_alpha>0:
                hi[py,px]=cloud_col*cloud_alpha

    img=hi.reshape(H,SS,W,SS,3).mean(axis=(1,3))
    img=img/(1+img)
    img=np.clip((img-0.5)*1.1+0.5,0,1)
    Image.fromarray((img**(1/2.2)*255).astype(np.uint8)).save(out_path)
    print(f'[parallax {frame+1}/{n_frames}] {time.time()-t0:.1f}s -> {out_path}')


def main():
    import sys
    # 地表：用 L1 合成图（含云）或 Blue Marble（无云）
    surf_path = os.path.join(ROOT,'textures','blue_marble.jpg')
    cloud_path = os.path.join(ROOT,'out','truecolor_l1.png')
    if not os.path.exists(surf_path) or not os.path.exists(cloud_path):
        print('[warn] missing textures'); return
    surf=load(surf_path,(4096,2048))
    cloud=load(cloud_path,(4096,4435))
    n=int(sys.argv[1]) if len(sys.argv)>1 else 1
    for i in range(n):
        render(i,n,surf,cloud,os.path.join(OUT,f'parallax_{i:04d}.png'))


if __name__=='__main__': main()
