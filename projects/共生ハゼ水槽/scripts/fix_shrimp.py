import sys,numpy as np
sys.path.insert(0,sys.path[0])
from glbio import load
from glbwrite import write,normals_of
from holefill import boundary_loops
from holefill2 import fill_flat
src,dst,comp=sys.argv[1],sys.argv[2],sys.argv[3]
j,P,UV,I,img=load(src);N=normals_of(src);r=np.load(comp)
key=np.round(P,5);_,w=np.unique(key,axis=0,return_inverse=True);w=w.ravel()
yc=0.848
inreg=(r[I]==4997).all(1)&(P[I][:,:,1]>yc).all(1)
T=np.where(inreg)[0]
par={}
def f(a):
    par.setdefault(a,a)
    while par[a]!=a: par[a]=par[par[a]];a=par[a]
    return a
for t in w[I[T]]:
    a=f(t[0]);par[f(t[1])]=a;par[f(t[2])]=a
groups={}
for ti in T: groups.setdefault(f(w[I[ti,0]]),[]).append(ti)
bad=[g for g in groups.values() if P[I[g]].reshape(-1,3)[:,1].max()<0.92 and P[I[g]].reshape(-1,3)[:,2].mean()<-0.21 and len(g)>10]
assert len(bad)==1,[len(b) for b in bad]
pw=np.unique(w[I[bad[0]]])
good=np.unique(np.concatenate([w[I[g]].ravel() for g in groups.values() if P[I[g]].reshape(-1,3)[:,1].max()>0.92]))
ystop=float(sys.argv[4]) if len(sys.argv)>4 else 0.842
for it in range(int(sys.argv[5]) if len(sys.argv)>5 else 2):
    t=np.isin(w[I],pw).any(1)&(r[I]==4997).all(1)
    cand=np.unique(w[I[t]].ravel())
    yv=np.zeros(w.max()+1);yv[w]=P[:,1]
    cand=cand[(~np.isin(cand,good))&(yv[cand]>ystop)]
    pw=np.union1d(pw,cand)
rm=np.isin(w[I],pw).any(1);K=I[~rm]
from earfill import fill_ear
before=set(map(lambda l:tuple(sorted(l)),boundary_loops(P,I)))
loops=[l for l in boundary_loops(P,K) if tuple(sorted(l)) not in before and P[l,1].mean()>0.8 and P[l,0].mean()>0.08]
print('removed',rm.sum(),'loops',[len(l) for l in loops])
def pick(L):
    # palm colour just below the hole
    c=P[L].mean(0);cand=np.where((r==4997)&(P[:,1]<P[L,1].min()-0.004))[0]
    k=cand[np.argmin(np.linalg.norm(P[cand]-c,axis=1))];return UV[k]
inloop=set(np.concatenate(loops).tolist())
def pick2(L):
    c=P[L].mean(0);cand=np.where((r==4997)&~np.isin(w,pw)&~np.isin(np.arange(len(P)),list(inloop))&~np.isin(w,good))[0]
    k=cand[np.argmin(np.linalg.norm(P[cand]-c,axis=1))];return UV[k]
A=np.asarray(img.convert('RGB')).astype(float);H,W=A.shape[:2]
# colour of palm just around the hole
L0=np.concatenate(loops);ringpal=[i for i in L0 if not np.isin(w[i],good)]
ymin=P[L0,1].min();cen0=P[L0].mean(0)
pal=np.where((r==4997)&(P[:,1]<ymin)&(P[:,1]>ymin-0.015)&(np.linalg.norm(P[:,[0,2]]-cen0[[0,2]],axis=1)<0.03))[0]
cols=np.array([A[int(np.clip(UV[i,1]*H,0,H-1)),int(np.clip(UV[i,0]*W,0,W-1))] for i in pal]);col=np.median(cols,0)
# find an empty (dark, flat) 16x16 block in the atlas
from PIL import Image as _I
S=64;A2=np.zeros((H+S,W,3));A2[:H]=A;A2[H:]=col;img=_I.fromarray(A2.astype(np.uint8))
UV=UV.copy();UV[:,1]=UV[:,1]*H/(H+S)
patch_uv=np.array([0.5,(H+S/2)/(H+S)],np.float32);best=(0,H)
print('patch colour',col.round(),'at',best)
P2,N2,U2,K2=fill_ear(P,N,UV,K,loops,lambda L:patch_uv)
from smooth import smooth_region
seed=np.concatenate([P[l] for l in loops]);fz=P[np.isin(w,good)]
P2,nreg=smooth_region(P2,K2,seed,fz,rings=int(sys.argv[6]) if len(sys.argv)>6 else 1,iters=25)
print('smoothed',nreg)
# recompute normals near the patch (area weighted, welded)
key=np.round(P2,5);_,w2=np.unique(key,axis=0,return_inverse=True);w2=w2.ravel()
fn=np.cross(P2[K2[:,1]]-P2[K2[:,0]],P2[K2[:,2]]-P2[K2[:,0]])
acc=np.zeros((w2.max()+1,3))
for k in range(3): np.add.at(acc,w2[K2[:,k]],fn)
cen=np.concatenate([P[l] for l in loops]).mean(0)
near=np.linalg.norm(P2-cen,axis=1)<0.02
nn=acc[w2]/ (np.linalg.norm(acc[w2],axis=1,keepdims=True)+1e-12)
N2=N2.copy();N2[near]=nn[near]
write(dst,[dict(P=P2,N=N2,UV=U2,I=K2,img=img,name='ニシキテッポウエビ')],'every-fish edit (source: Tripo, user-provided)')
