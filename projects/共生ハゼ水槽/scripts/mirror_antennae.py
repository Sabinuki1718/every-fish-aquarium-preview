"""Make the antennae symmetric: delete the right-side rods (x>0) beyond the head front and mirror the left-side rods."""
import sys,numpy as np
sys.path.insert(0,sys.path[0])
from glbio import load
from glbwrite import normals_of
from finalize import read,orient,write
src,orig,comp,dst=sys.argv[1:5]   # src: current shrimp (Y-up original frame), orig: Tripo original for component ids
YC=float(sys.argv[5]) if len(sys.argv)>5 else 0.78
j,P,UV,I,img=load(src);N=normals_of(src)
jo,Po,_,_,_=load(orig);r0=np.load(comp)
# map component ids by position (src keeps the original vertices first; extra fill vertices come after)
key=lambda A:[tuple(x) for x in np.round(A,5)]
d=dict(zip(key(Po),r0));r=np.array([d.get(k,-1) for k in key(P)])
kw=np.round(P,5);_,w=np.unique(kw,axis=0,return_inverse=True);w=w.ravel()
T=np.where((r[I]==3298).all(1)&(P[I][:,:,1]>YC).all(1))[0]
par={}
def f(a):
    par.setdefault(a,a)
    while par[a]!=a: par[a]=par[par[a]];a=par[a]
    return a
for t in w[I[T]]:
    a=f(t[0]);par[f(t[1])]=a;par[f(t[2])]=a
groups={}
for ti in T: groups.setdefault(f(w[I[ti,0]]),[]).append(ti)
left=[];right=[]
for g in groups.values():
    Q=P[I[g]].reshape(-1,3)
    if Q[:,1].max()<0.84: continue
    xs=Q[:,0].mean()
    (left if xs<0 else right).append(g)
print('left rods',[len(g) for g in left],'right rods',[len(g) for g in right])
rm=np.zeros(len(I),bool)
for g in right: rm[g]=True
# also drop the triangles bridging the cut that only touch deleted rod vertices
rv=np.unique(w[I[np.concatenate(right)]]) if right else np.array([],int)
K=I[~rm]
# mirror left rods
add_P=[];add_N=[];add_U=[];add_I=[];off=len(P)
for g in left:
    v=np.unique(I[g]);mp=-np.ones(len(P),int);mp[v]=np.arange(len(v))+off
    q=P[v].copy();q[:,0]*=-1;n=N[v].copy();n[:,0]*=-1
    add_P.append(q);add_N.append(n);add_U.append(UV[v]);add_I.append(mp[I[g]][:,::-1]);off+=len(v)
P2=np.concatenate([P]+add_P);N2=np.concatenate([N]+add_N);U2=np.concatenate([UV]+add_U);I2=np.concatenate([K]+add_I)
from glbwrite import write as w2
w2(dst,[dict(P=P2,N=N2,UV=U2,I=I2,img=img)])
print('ok',len(P2))
