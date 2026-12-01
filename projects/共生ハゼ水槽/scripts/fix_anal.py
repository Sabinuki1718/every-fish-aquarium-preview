import sys,numpy as np
sys.path.insert(0,sys.path[0])
from glbio import load
from paint import triset,write_glb
src,dst=sys.argv[1],sys.argv[2]
j,P,UV,I,img=load(src)
cond=lambda P:(P[:,2]<-0.075)&(P[:,1]>0.15)&(P[:,1]<0.55)&(np.abs(P[:,0])<0.015)
T=triset(P,I,cond)
fv=P[np.unique(T)]
bins=np.linspace(0.15,0.55,41);edge=np.array([fv[(fv[:,1]>=a)&(fv[:,1]<b),2].min() if ((fv[:,1]>=a)&(fv[:,1]<b)).any() else np.nan for a,b in zip(bins[:-1],bins[1:])])
yc=(bins[:-1]+bins[1:])/2;ok=~np.isnan(edge);yc,edge=yc[ok],edge[ok]
# smooth edge
edge=np.convolve(np.pad(edge,2,mode='edge'),np.ones(5)/5,'valid')
A=np.asarray(img).astype(np.float32).copy();H,W=A.shape[:2]
base=-0.072
yellow=np.array([238,206,105],np.float32);blue=np.array([60,140,225],np.float32)
for t in T:
    uv=UV[t]*[W,H];p=P[t]
    x0,y0=np.floor(uv.min(0)).astype(int)-1;x1,y1=np.ceil(uv.max(0)).astype(int)+1
    xs,ys=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1));pts=np.stack([xs.ravel()+.5,ys.ravel()+.5],1)
    a,b,c=uv;v0=b-a;v1=c-a;d=v0[0]*v1[1]-v0[1]*v1[0]
    if abs(d)<1e-9: continue
    q=pts-a;l1=(q[:,0]*v1[1]-q[:,1]*v1[0])/d;l2=(v0[0]*q[:,1]-v0[1]*q[:,0])/d;l0=1-l1-l2
    m=(l0>-0.05)&(l1>-0.05)&(l2>-0.05)
    if not m.any(): continue
    pos=(l0[m,None]*p[0]+l1[m,None]*p[1]+l2[m,None]*p[2])
    e=np.interp(pos[:,1],yc,edge);f=np.clip((base-pos[:,2])/(base-e),0,1.2)
    px=pts[m].astype(int);px[:,0]=np.clip(px[:,0],0,W-1);px[:,1]=np.clip(px[:,1],0,H-1)
    col=A[px[:,1],px[:,0]];lum=col.mean(1,keepdims=True)/200
    w=np.clip((f-0.86)/0.06,0,1)[:,None]
    tint=yellow*(1-w)+blue*w
    A[px[:,1],px[:,0]]=np.clip(tint*np.clip(lum,0.6,1.1)*0.6+col*0.4,0,255)
from PIL import Image
write_glb(src,dst,Image.fromarray(A.astype(np.uint8)))
print('ok',len(T))
