import numpy as np
def gaussian_filter1d(a,s,axis=-1,mode='reflect'):
    a=np.moveaxis(np.asarray(a,float),axis,0); r=int(4*s+.5); k=np.exp(-.5*(np.arange(-r,r+1)/s)**2); k/=k.sum(); n=len(a); i=np.arange(-r,n+r); i=i.clip(0,n-1) if mode=='nearest' else (lambda j:np.where(j>=n,2*n-1-j,j))(i%(2*n)); p=a[i]; return np.moveaxis(sum(w*p[j:j+n] for j,w in enumerate(k)),0,axis)
def distance_transform_edt(m,return_distances=False,return_indices=True):
    m=np.asarray(m); H,W=m.shape; Y,X=np.mgrid[0:H,0:W].astype(np.int32); by=np.where(m,-99999,Y).astype(np.int32); bx=np.where(m,-99999,X).astype(np.int32); st=1<<int(np.ceil(np.log2(max(H,W)))-1); steps=[]
    while st: steps.append(st); st//=2
    for st in steps+[1]:
        D=(by-Y).astype(np.int64)**2+(bx-X).astype(np.int64)**2
        for dy in(-st,0,st):
            for dx in(-st,0,st):
                if not(dy or dx) or abs(dy)>=H or abs(dx)>=W: continue
                a=(slice(max(0,-dy),H-max(0,dy)),slice(max(0,-dx),W-max(0,dx))); b=(slice(max(0,dy),H-max(0,-dy)),slice(max(0,dx),W-max(0,-dx))); cy,cx=by[b].copy(),bx[b].copy(); d=(cy-Y[a]).astype(np.int64)**2+(cx-X[a]).astype(np.int64)**2; u=d<D[a]; by[a]=np.where(u,cy,by[a]); bx[a]=np.where(u,cx,bx[a]); D[a]=np.where(u,d,D[a])
    return np.stack([by.clip(0,H-1),bx.clip(0,W-1)])
