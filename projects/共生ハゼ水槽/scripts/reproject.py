"""Repaint the flank texture under the (Tripo-painted) pectoral by projecting the user's side photo."""
import sys,numpy as np
sys.path.insert(0,sys.path[0])
from glbio import load
from glbwrite import normals_of
from paint import write_glb
from PIL import Image,ImageOps
src,photo,dst=sys.argv[1],sys.argv[2],sys.argv[3]
X0,S,Y0,SZ=[float(v) for v in sys.argv[4:8]]            # imgx = X0+(1-y)*S, imgy = Y0 - z*SZ
y_lo,y_hi=[float(v) for v in sys.argv[8:10]]
j,P,UV,I,img=load(src);N=normals_of(src)
ph=np.asarray(ImageOps.exif_transpose(Image.open(photo)).convert('RGB')).astype(np.float32);PH,PW=ph.shape[:2]
A=np.asarray(img).astype(np.float32).copy();H,W=A.shape[:2]
def wy(y):  # feather along length
    return np.clip((y-y_lo)/0.03,0,1)*np.clip((y_hi-y)/0.015,0,1)
cen=P[I].mean(1);nx=np.abs(N[I].mean(1)[:,0])
sel=(cen[:,1]>y_lo-0.01)&(cen[:,1]<y_hi+0.01)&(nx>0.2)&(cen[:,2]>-0.095)&(cen[:,2]<0.07)
Acc=np.zeros((H,W,3),np.float32);Wt=np.zeros((H,W),np.float32)
for t in I[sel]:
    uv=UV[t]*[W,H];p=P[t];nn=N[t]
    x0,y0=np.floor(uv.min(0)).astype(int)-1;x1,y1=np.ceil(uv.max(0)).astype(int)+1
    xs,ys=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1));pts=np.stack([xs.ravel()+.5,ys.ravel()+.5],1)
    a,b,c=uv;v0=b-a;v1=c-a;d=v0[0]*v1[1]-v0[1]*v1[0]
    if abs(d)<1e-9: continue
    q=pts-a;l1=(q[:,0]*v1[1]-q[:,1]*v1[0])/d;l2=(v0[0]*q[:,1]-v0[1]*q[:,0])/d;l0=1-l1-l2
    m=(l0>-0.02)&(l1>-0.02)&(l2>-0.02)
    if not m.any(): continue
    L=np.stack([l0[m],l1[m],l2[m]],1);pos=L@p;nrm=L@nn
    ix=X0+(1-pos[:,1])*S;iy=Y0-pos[:,2]*SZ
    ok=(ix>=0)&(ix<PW-1)&(iy>=0)&(iy<PH-1)
    col=ph[np.clip(iy.astype(int),0,PH-1),np.clip(ix.astype(int),0,PW-1)]
    bright=(col.min(1)>238)
    w=wy(pos[:,1])*np.clip((np.abs(nrm[:,0])-0.3)/0.25,0,1)*ok*(~bright)
    px=pts[m].astype(int);px[:,0]=np.clip(px[:,0],0,W-1);px[:,1]=np.clip(px[:,1],0,H-1)
    np.add.at(Acc,(px[:,1],px[:,0]),col*w[:,None]);np.add.at(Wt,(px[:,1],px[:,0]),w)
cnt=np.zeros((H,W),np.float32)
for t in I[sel]: pass
has=Wt>0
# Wt is a sum of weights over overlapping samples; normalise colour, cap blend weight at 1
colr=np.zeros_like(Acc);colr[has]=Acc[has]/Wt[has,None]
bw=np.clip(Wt,0,1)
# match brightness/colour of photo to texture on the unaffected surroundings (simple per-channel gain)
A[has]=A[has]*(1-bw[has,None])+colr[has]*bw[has,None]
write_glb(src,dst,Image.fromarray(np.clip(A,0,255).astype(np.uint8)))
print('repainted texels',int(has.sum()))
