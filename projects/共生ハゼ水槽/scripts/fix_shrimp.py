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
touch=np.isin(w[I],pw).any(1)
ring=np.setdiff1d(np.unique(w[I[touch]].ravel()),pw)
vi_ring=np.where(np.isin(w,ring))[0];c=P[vi_ring].mean(0)
P=P.copy();vi=np.where(np.isin(w,pw))[0]
# pull prong verts to the base ring, keep a slight dome
P[vi]=c+(P[vi]-c)*0.12
print('collapsed',len(vi),'ring',len(vi_ring))
write(dst,[dict(P=P,N=N,UV=UV,I=I,img=img,name='ニシキテッポウエビ')],'every-fish edit (source: Tripo, user-provided)')
