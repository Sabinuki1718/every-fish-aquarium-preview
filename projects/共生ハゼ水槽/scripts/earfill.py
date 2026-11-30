import numpy as np
def cr(u,v): return u[0]*v[1]-u[1]*v[0]
def earclip(pts2):
    n=len(pts2);idx=list(range(n));tris=[]
    area=sum(pts2[i,0]*pts2[(i+1)%n,1]-pts2[(i+1)%n,0]*pts2[i,1] for i in range(n))
    sgn=1 if area>0 else -1
    def inside(p,a,b,c):
        d1=cr(b-a,p-a);d2=cr(c-b,p-b);d3=cr(a-c,p-c)
        return (d1>0 and d2>0 and d3>0) or (d1<0 and d2<0 and d3<0)
    guard=0
    while len(idx)>3 and guard<10000:
        guard+=1;m=len(idx);done=False
        for k in range(m):
            i0,i1,i2=idx[(k-1)%m],idx[k],idx[(k+1)%m];a,b,c=pts2[i0],pts2[i1],pts2[i2]
            if sgn*cr(b-a,c-b)<=1e-12: continue
            if any(inside(pts2[j],a,b,c) for j in idx if j not in (i0,i1,i2)): continue
            tris.append((i0,i1,i2));idx.pop(k);done=True;break
        if not done:  # degenerate: fall back
            tris.append((idx[-1],idx[0],idx[1]));idx.pop(0)
    tris.append(tuple(idx));return tris
def fill_ear(P,N,UV,T,loops,uv_pick):
    P=list(P);N=list(N);UV=list(UV);T=list(map(tuple,T))
    for L in loops:
        Q=np.array([P[i] for i in L]);c=Q.mean(0);_,_,Vt=np.linalg.svd(Q-c);e1,e2,nr=Vt
        pts2=np.stack([(Q-c)@e1,(Q-c)@e2],1)
        uv=uv_pick(L);base=len(P)
        for i in L: P.append(P[i]);N.append(N[i]);UV.append(UV[i] if uv is None else uv)
        for a,b,cidx in earclip(pts2): T.append((base+a,base+b,base+cidx))
    return np.array(P,np.float32),np.array(N,np.float32),np.array(UV,np.float32),np.array(T,np.uint32)
