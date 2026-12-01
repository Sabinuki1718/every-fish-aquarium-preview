import numpy as np
from collections import defaultdict
def boundary_loops(P,T):
    key=np.round(P,5);_,w=np.unique(key,axis=0,return_inverse=True);w=w.ravel()
    cnt=defaultdict(int);rep={}
    for t in T:
        for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])):
            k=tuple(sorted((w[a],w[b])));cnt[k]+=1;rep.setdefault(k,(a,b))
    nxt=defaultdict(list)
    for k,c in cnt.items():
        if c==1: a,b=rep[k];nxt[w[a]].append((w[b],a,b))
    loops=[];seen=set()
    for s in list(nxt):
        if s in seen: continue
        loop=[];cur=s
        while cur not in seen and cur in nxt:
            seen.add(cur);nb,a,b=nxt[cur][0];loop.append(a);cur=nb
        if len(loop)>=3: loops.append(loop)
    return loops
def fill(P,N,UV,T,loops,maxlen=200):
    P=list(P);N=list(N);UV=list(UV);T=list(map(tuple,T))
    for L in loops:
        if len(L)>maxlen: continue
        c=np.mean([P[i] for i in L],0);d=[np.linalg.norm(P[i]-c) for i in L];k=L[int(np.argmin(d))]
        ci=len(P);P.append(c);N.append(np.mean([N[i] for i in L],0));UV.append(UV[k])
        for i in range(len(L)):
            T.append((L[(i+1)%len(L)],L[i],ci))
    return np.array(P,np.float32),np.array(N,np.float32),np.array(UV,np.float32),np.array(T,np.uint32)
