import sys;sys.path.insert(0,sys.path[0]);from glbio import load;from glbwrite import write,normals_of;import numpy as np
from collections import defaultdict
j,P,UV,I,img=load('rock.glb');N=normals_of('rock.glb')
A=np.asarray(img.convert('RGB')).astype(float);H,W=A.shape[:2]
tu=UV[I].mean(1);C=A[np.clip((tu[:,1]*H).astype(int),0,H-1),np.clip((tu[:,0]*W).astype(int),0,W-1)]
r,g,b=C.T;c=P[I].mean(1)
warm=(r>g)&(g>=b-5)&(r-b>18)&(r>90)
coolish=(b>r+5)|((g>r+10)&(g>b-20))   # zoanthid blue/green/purple
key=np.floor(c[:,[0,2]]/0.03).astype(int)
# rock top per column from triangles that are clearly rock/zoa (not warm) — use 80th pct height of cool ones
ys=defaultdict(list)
for k,y,cl in zip(map(tuple,key),c[:,1],~warm):
    if cl: ys[k].append(y)
zone=(c[:,0]<float(sys.argv[1]))&(c[:,1]>0.2)
rm=warm&(c[:,1]>0.15)
rm|=zone&~coolish&(c[:,1]>float(sys.argv[2]))
brown=(r>b+8)&(r>=g)
rm|=(c[:,0]<float(sys.argv[1]))&brown&(c[:,1]>0.08)
K=np.where(~rm)[0]
kq=np.round(P,5);_,w=np.unique(kq,axis=0,return_inverse=True);w=w.ravel()
par=np.arange(w.max()+1)
def f(a):
    while par[a]!=a: par[a]=par[par[a]];a=par[a]
    return a
for t in w[I[K]]:
    a=f(t[0]);par[f(t[1])]=a;par[f(t[2])]=a
root=np.array([f(w[I[t,0]]) for t in K]);u,cn=np.unique(root,return_counts=True);big=u[np.argmax(cn)]
keep=K[root==big];print(len(I),len(keep))
write('rock_cut.glb',[dict(P=P,N=N,UV=UV,I=I[keep],img=img)]);np.save('rock_keep.npy',keep)
