import numpy as np
def fill_flat(P,N,UV,T,loops):
    P=list(P);N=list(N);UV=list(UV);T=list(map(tuple,T));P0=np.array(P)
    for L in loops:
        c=np.mean([P[i] for i in L],0)
        tgt=c*np.array([0.9,1,0.9])+np.array([0,-0.012,0])
        d=np.linalg.norm(P0-tgt,axis=1);d[list(L)]=1e9;k=int(np.argmin(d));uv=UV[k]
        base=len(P);n=len(L)
        for i in L: P.append(P[i]);N.append(N[i]);UV.append(uv)
        P.append(c);N.append(np.mean([N[i] for i in L],0));UV.append(uv)
        for i in range(n): T.append((base+(i+1)%n,base+i,base+n))
    return np.array(P,np.float32),np.array(N,np.float32),np.array(UV,np.float32),np.array(T,np.uint32)
