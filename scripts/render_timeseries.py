#!/usr/bin/env python3
"""时间序列渲染：4 帧云层随 L1 观测时间演变 + 相机缓慢运镜。
输入 textures/sequence/cloud_00..03.png（云 alpha 单通道）
输出 out/frames/ts_00..03.png
"""
import os, math, time, numpy as np
from PIL import Image
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEQ=os.path.join(ROOT,'textures','sequence'); OUT=os.path.join(ROOT,'out','frames')
os.makedirs(OUT,exist_ok=True)
W,H=1280,720; STEPS=32; R=1.0; SAT_LON=105.0; RE=6378.0; TOP=1.0+16/RE

def ray(o,d,r):
 b=2*np.dot(o,d);c=np.dot(o,o)-r*r;disc=b*b-4*c
 if disc<0:return None
 t=(-b-math.sqrt(disc))/2
 return [t] if t>0 else None

def uv(p):
 n=p/np.linalg.norm(p);lat=math.asin(max(-1,min(1,n[2])));lon=math.atan2(n[1],n[0])
 lam=lon-math.radians(SAT_LON);Hs=35786.0
 sx=Hs-RE*math.cos(lat)*math.cos(lam);sy=-RE*math.cos(lat)*math.sin(lam);sz=RE*math.sin(lat)
 cfac=0.15/(10992/2)
 return np.clip((math.atan2(sy,sx)/cfac+5496)/10992,0,.999),np.clip((-math.atan2(sz,sx)/cfac+5956)/11912,0,.999),sx>0

def render(i,mask,out):
 t0=time.time()
 lon0=math.radians(SAT_LON);rad=np.array([math.cos(lon0),math.sin(lon0),.1]);rad/=np.linalg.norm(rad)
 tan=np.array([-math.sin(lon0),math.cos(lon0),0]);tan/=np.linalg.norm(tan)
 k=i/3
 cam=rad*(1.06+.02*k)+tan*(.1*k)
 fwd=tan*.90-rad*(.18+.04*k);fwd/=np.linalg.norm(fwd)
 right=np.cross(fwd,rad);right/=np.linalg.norm(right);up=np.cross(right,fwd)
 th=math.tan(math.radians(52)/2)
 img=np.zeros((H,W,3),np.float32);img[:]=[.002,.004,.012]
 h,w=mask.shape
 for py in range(H):
  ny=(.5-(py+.5)/H)*2
  for px in range(W):
   nx=((px+.5)/W-.5)*2
   d=fwd+right*nx*th*(W/H)+up*ny*th;d/=np.linalg.norm(d)
   # 地表（简化：深蓝海洋+褐色陆地近似，用云图反照）
   tg=ray(cam,d,1.0)
   if tg is None: continue
   hit=cam+d*tg;u,v,ok=uv(hit)
   if not ok:continue
   # 用云 alpha 反推：云少处是地表（偏褐蓝）
   ca=mask[int(v*h)%h,int(u*w)%w]/255.0
   surf=np.array([.18,.22,.26])*(1-.4*k)  # 地表暗色
   mu=max(0,float(np.dot(hit,-d)))
   surf+=np.array([.05,.14,.3])*(1-mu)**5*.6
   # 云 raymarch（在薄壳内）
   tc=ray(cam,d,TOP)
   if tc:
    step=max(0.001,tc[0])/STEPS
    T=1.0;sc=np.zeros(3,np.float32)
    for s in range(STEPS):
     tt=tc[0]+(s+.5)*step
     if tt>tg[0]:break
     p=cam+d*tt;u2,v2,ok2=uv(p)
     if not ok2:continue
     c=mask[int(v2*h)%h,int(u2*w)%w]/255.0
     if c<.1:continue
     sigma=c*.8;sint=(1-math.exp(-sigma*step))/max(sigma,1e-6)*sigma
     cc=np.array([.92,.94,.98])*(.5+.5*mu)
     sc+=T*sint*cc;T*=math.exp(-sigma*step)
     if T<.02:break
    surf=sc+T*surf
   img[py,px]=surf
 img=img/(1+img);img=np.clip((img-.5)*1.1+.5,0,1)
 Image.fromarray((img**(1/2.2)*255).astype(np.uint8)).save(out)
 print(f'[ts {i+1}/4] {time.time()-t0:.1f}s')

def main():
 for i in range(4):
  m=np.array(Image.open(os.path.join(SEQ,f'cloud_{i:02d}.png')).convert('L'))
  render(i,m,os.path.join(OUT,f'ts_{i:02d}.png'))
if __name__=='__main__':main()
