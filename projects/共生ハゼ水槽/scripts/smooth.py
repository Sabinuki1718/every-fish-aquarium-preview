import numpy as np
from collections import defaultdict
def smooth_region(P,T,seed_pos,frozen_pos,rings=1,iters=20,lam=0.6):
    key=np.round(P,5);_,w=np.unique(key,axis=0,return_inverse=True);w=w.ravel()
    nb=defaultdict(set)
    for t in w[T]:
        for a in t:
            for b in t:
                if a!=b: nb[a].add(b)
    def wid(pos): return set(w[np.where(np.isin(np.round(P,5).view([('',P.dtype)]*3).ravel(),np.round(pos,5).astype(P.dtype).view([('',P.dtype)]*3).ravel()))[0]])
    region=wid(seed_pos);frozen=wid(frozen_pos) if len(frozen_pos) else set()
    for _ in range(rings):
        region|=set().union(*[nb[a] for a in region])
    region-=frozen
    pos={g:P[w==g][0].copy() for g in set(nb)}
    for _ in range(iters):
        new={}
        for g in region:
            m=np.mean([pos[n] for n in nb[g]],0);new[g]=pos[g]*(1-lam)+m*lam
        pos.update(new)
    P=P.copy()
    for g in region: P[w==g]=pos[g]
    return P,len(region)
