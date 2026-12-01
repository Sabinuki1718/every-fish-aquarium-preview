"""Procedural tree-like soft coral (ウミトサカ): translucent pale-pink trunk, branching twigs, polyp clusters."""
import numpy as np
from PIL import Image
rng=np.random.default_rng(7)
# colour atlas 64x16: columns = trunk(base) .. twig .. polyp
def atlas():
    W=128;A=np.zeros((8,W,3))
    c0=np.array([240,226,220]);c1=np.array([228,176,164]);c2=np.array([236,180,168])
    for x in range(W):
        t=x/(W-1)
        A[:,x]=c0*(1-t)+c1*t if t<0.75 else c2
    return Image.fromarray(A.astype(np.uint8))
def frame(d):
    d=d/np.linalg.norm(d);a=np.array([0,0,1.0]) if abs(d[2])<0.9 else np.array([1.0,0,0])
    u=np.cross(d,a);u/=np.linalg.norm(u);v=np.cross(d,u);return u,v
class M:
    def __init__(s): s.P=[];s.N=[];s.U=[];s.I=[]
    def tube(s,pts,radii,uvx,sides=6):
        base=len(s.P);n=len(pts)
        for i in range(n):
            d=pts[min(i+1,n-1)]-pts[max(i-1,0)];u,v=frame(d)
            for k in range(sides):
                a=2*np.pi*k/sides;nn=np.cos(a)*u+np.sin(a)*v
                s.P.append(pts[i]+nn*radii[i]);s.N.append(nn);s.U.append([uvx[i],0.5])
        for i in range(n-1):
            for k in range(sides):
                a=base+i*sides+k;b=base+i*sides+(k+1)%sides;c=a+sides;d=b+sides
                s.I+= [[a,c,b],[b,c,d]]
    def blob(s,c,r,uvx):
        V=np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]],float)
        F=[[0,2,4],[2,1,4],[1,3,4],[3,0,4],[2,0,5],[1,2,5],[3,1,5],[0,3,5]]
        b=len(s.P)
        for v in V: s.P.append(c+v*r);s.N.append(v);s.U.append([uvx,0.5])
        s.I+= [[b+f[0],b+f[1],b+f[2]] for f in F]
def build(root,up,height,lean):
    m=M()
    def branch(p,d,length,r,depth,uv0):
        segs=max(3,int(6-depth));pts=[p];dd=d.copy()
        for i in range(segs):
            dd=dd+rng.normal(0,0.10,3)+lean*0.04+np.array([0,0.16,0]);dd/=np.linalg.norm(dd)
            pts.append(pts[-1]+dd*length/segs)
        pts=np.array(pts);t=np.linspace(0,1,len(pts))
        radii=r*(1-0.45*t);uv=uv0+(0.12)*t
        m.tube(pts,radii,np.clip(uv,0,0.74),sides=6 if depth<2 else 4)
        if depth>=5 or r<0.0026:
            tip=pts[-1]
            for _ in range(rng.integers(7,11)):
                m.blob(tip+dd*rng.uniform(0,0.014)+rng.normal(0,0.008,3),rng.uniform(0.0045,0.008),0.9)
            return
        nb=rng.integers(3,5) if depth>0 else 6
        for k in range(nb):
            ti=rng.uniform(0.45,1.0) if depth>0 else rng.uniform(0.6,1.0)
            i=int(ti*(len(pts)-1));q=pts[i]
            if depth==0:
                ang=-1.1+2.0*k/(nb-1)+rng.normal(0,0.12)   # fan in the x-y plane, leaning left
                nd=np.array([np.sin(ang)-0.35,np.cos(ang),rng.normal(0,0.35)]);nd/=np.linalg.norm(nd)
                branch(q,nd,length*rng.uniform(2.6,3.4),radii[i]*0.6,1,uv[i])
            else:
                nd=dd+rng.normal(0,0.7,3)+lean*0.15;nd/=np.linalg.norm(nd)
                branch(q,nd,length*rng.uniform(0.6,0.78),radii[i]*0.72,depth+1,uv[i])
        # polyp fuzz along this branch's outer part
        if depth>=2:
            for i in range(len(pts)//3,len(pts)):
                for _ in range(2): m.blob(pts[i]+rng.normal(0,r*1.8,3),rng.uniform(0.003,0.005),0.9)
    branch(np.array(root,float),np.array(up,float)/np.linalg.norm(up),height*0.12,0.05,0,0.0)
    P=np.array(m.P,np.float32);N=np.array(m.N,np.float32);U=np.array(m.U,np.float32);I=np.array(m.I,np.uint32)
    return P,N,U,I,atlas()
