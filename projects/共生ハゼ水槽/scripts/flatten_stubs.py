import numpy as np
def flatten(P,used_mask,ybox=(0.72,0.80),zmin=-0.02,thr=0.0025,iters=3,cz=-0.012):
    P=P.copy();moved=set()
    for _ in range(iters):
        idx=np.where(used_mask)[0]
        Q=P[idx];r=np.hypot(Q[:,0],Q[:,2]-cz);th=np.arctan2(Q[:,2]-cz,Q[:,0])
        cand=np.where((Q[:,1]>ybox[0])&(Q[:,1]<ybox[1])&(Q[:,2]>zmin)&(np.abs(Q[:,0])>0.02))[0]
        for k in cand:
            nb=(np.abs(Q[:,1]-Q[k,1])<0.012)&(np.abs(np.angle(np.exp(1j*(th-th[k]))))<0.3)
            nb[k]=False
            if nb.sum()<5: continue
            ref=np.median(r[nb])
            if r[k]>ref+thr:
                f=ref/r[k];i=idx[k];P[i,0]*=f;P[i,2]=cz+(P[i,2]-cz)*f;moved.add(i)
    return P,moved
