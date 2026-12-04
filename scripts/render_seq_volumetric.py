#!/usr/bin/env python3
"""高质量时间序列：每帧用真实 FY-4B L1 RGB + 云 alpha + 物理 CTH 驱动体积渲染。
复用 render_volumetric_jpg.py 的质量管线，但纹理按帧替换。
"""
import os, math, time, numpy as np
from PIL import Image
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEQ=os.path.join(ROOT,'textures','sequence'); OUT=os.path.join(ROOT,'out','frames')
LAYERS=os.path.join(ROOT,'textures','layers')
W,H=1280,720; STEPS=40; LIGHT=3; RE=6378.0; SAT_LON=105.0
TOP=1.0+16/RE

def ray(o,d,r):
 b=2*np.dot(o,d);c=np.dot(o,o)-r*r;disc=b*b-4*c
 if disc<0:return None
 t=(-b-math.sqrt(disc))/2
 t2=(-b+math.sqrt(disc))/2
 return sorted([x for x in (t,t2) if x>0])

def uv(p):
 n=p/np.linalg.norm(p);lat=math.asin(max(-1,min(1,n[2])));lon=math.atan2(n[1],n[0])
 lam=lon-math.radians(SAT_LON);Hs=35786.0
 sx=Hs-RE*math.cos(lat)*math.cos(lam);sy=-RE*math.cos(lat)*math.sin(lam);sz=RE*math.sin(lat)
 cfac=0.15/(10992/2)
 ok=sx>0
 return np.clip((math.atan2(sy,sx)/cfac+5496)/10992,0,.999),np.clip((-math.atan2(sz,sx)/cfac+5956)/11912,0,.999),ok

def sample(tex,u,v):
 h,w=tex.shape[:2];x=max(0,min(w-1,u*w-.5));y=max(0,min(h-1,v*h-.5))
 x0=int(x);y0=int(y);fx=x-x0;fy=y-y0;x1=min(w-1,x0+1);y1=min(h-1,y0+1)
 return (tex[y0,x0]*(1-fx)*(1-fy)+tex[y0,x1]*fx*(1-fy)+tex[y1,x0]*(1-fx)*fy+tex[y1,x1]*fx*fy)

def render(i,rgb,cloud,height,out):
 t0=time.time()
 lon0=math.radians(SAT_LON);rad=np.array([math.cos(lon0),math.sin(lon0),.1]);rad/=np.linalg.norm(rad)
 tan=np.array([-math.sin(lon0),math.cos(lon0),0]);tan/=np.linalg.norm(tan)
 k=i/3
 cam=rad*(1.055+.02*k)+tan*(.12*k)
 fwd=tan*.90-rad*(.18+.05*k);fwd/=np.linalg.norm(fwd)
 right=np.cross(fwd,rad);right/=np.linalg.norm(right);up=np.cross(right,fwd)
 th=math.tan(math.radians(52)/2);sun=np.array([.8,.3,.4]);sun/=np.linalg.norm(sun)
 img=np.zeros((H,W,3),np.float32);img[:]=[.002,.004,.012]
 ch,cw=cloud.shape[:2]; hh,hw=height.shape
 for py in range(H):
  ny=(.5-(py+.5)/H)*2
  for px in range(W):
   nx=((px+.5)/W-.5)*2
   d=fwd+right*nx*th*(W/H)+up*ny*th;d/=np.linalg.norm(d)
   # 地表
   tg=ray(cam,d,1.0);ground=None
   if tg:
    hit=cam+d*tg[0];u,v,ok=uv(hit)
    if ok: ground=sample(rgb,u,v)*.85+np.array([.03,.08,.2])*(1-max(0,float(np.dot(hit,-d))))**5
   # 云壳
   hits=ray(cam,d,TOP);T=1.;sc=np.zeros(3,np.float32)
   if hits:
    te=hits[0];tx=hits[1] if len(hits)>1 else te
    if tg: tx=min(tx,tg[0])
    if tx>te:
     step=(tx-te)/STEPS
     for s in range(STEPS):
      p=cam+d*(te+(s+.5)*step);u,v,ok=uv(p)
      if not ok:continue
      ca=cloud[int(v*ch)%ch,int(u*cw)%cw]/255.
      if ca<.1:continue
      hv=height[int(v*hh)%hh,int(u*hw)%hw]
      z=1-(np.linalg.norm(p)-1)/(TOP-1)
      if z>hv+.15:continue
      prof=max(0,1-abs(z-.45)*2)
      dens=ca*prof*.9
      if dens<.01:continue
      sigma=dens*1.2;sint=(1-math.exp(-sigma*step))/max(sigma,1e-6)*sigma
      mu=max(0,float(np.dot(d,sun)))
      cc=np.array([.94,.96,1.])*(.45+.55*mu)
      sc+=T*sint*cc;T*=math.exp(-sigma*step)
      if T<.02:break
   bg=ground if ground is not None else np.array([.01,.02,.05])
   img[py,px]=sc+T*bg
 img=img/(1+img);img=np.clip((img-.5)*1.1+.5,0,1)
 Image.fromarray((img**(1/2.2)*255).astype(np.uint8)).save(out)
 print(f'[seq-vol {i+1}/4] {time.time()-t0:.1f}s')

def main():
 ht=np.load(os.path.join(LAYERS,'cth_physical.npy')).astype(np.float32)/16.
 for i in range(4):
  rgb=np.array(Image.open(os.path.join(SEQ,f'rgb_{i:02d}.png')).convert('RGB'))
  cl=np.array(Image.open(os.path.join(SEQ,f'cloud_{i:02d}.png')).convert('L'))
  render(i,rgb,cl,ht,os.path.join(OUT,f'seq_vol_{i:02d}.png'))
if __name__=='__main__':main()
