"""numpy + Pillow stand-in for the few OpenCV calls the generator uses (trial only)."""
import numpy as np, io
from PIL import Image, ImageDraw, ImageFilter
INTER_NEAREST,INTER_LINEAR,INTER_CUBIC,INTER_AREA,INTER_LANCZOS4=0,1,2,3,4
BORDER_CONSTANT,BORDER_REPLICATE,BORDER_REFLECT=0,1,2
LINE_AA=16; MORPH_OPEN=2; NORMAL_CLONE=1; CV_32F=5; COLOR_BGR2HSV=40; COLOR_BGR2GRAY=6
IMWRITE_PNG_COMPRESSION=16; IMWRITE_PNG_STRATEGY=17
def _cast(o,dt): return np.clip(np.rint(o),0,255).astype(np.uint8) if dt==np.uint8 else o.astype(dt)
def imread(p,f=1):
    a=np.asarray(Image.open(p).convert('RGBA' if f==-1 and str(p).endswith('png') else 'RGB')); return a[...,[2,1,0]+([3] if a.shape[2]==4 else [])].copy()
def _pil(a): return Image.fromarray(a if a.ndim==2 else a[...,[2,1,0]+([3] if a.shape[2]==4 else [])])
def _q(p): return dict(zip(p[::2],p[1::2])).get(1,92) if p else 92
def imwrite(p,a,pr=()):
    im=_pil(np.asarray(a).astype(np.uint8)); im.save(p,quality=_q(pr)) if str(p).endswith('jpg') else im.save(p); return True
def imencode(e,a,pr=()):
    b=io.BytesIO(); _pil(a).save(b,**(dict(format='JPEG',quality=_q(pr)) if 'jpg' in e else dict(format='PNG'))); return True,np.frombuffer(b.getvalue(),np.uint8)
def _conv(a,k,ax):
    r=len(k)//2; n=a.shape[ax]; i=np.arange(-r,n+r); m=max(2*(n-1),1); i=np.abs(i)%m; i=np.where(i>=n,m-i,i) if n>1 else i*0
    p=np.take(a,i,ax); o=np.zeros_like(a)
    for j,w in enumerate(k): o+=w*(p[j:j+n] if ax==0 else p[:,j:j+n])
    return o
def GaussianBlur(a,ks,sx,borderType=None,sigmaY=None):
    r=int(np.ceil(3*sx)); k=np.exp(-.5*(np.arange(-r,r+1)/sx)**2); k=(k/k.sum()).astype(np.float32); f=np.asarray(a).astype(np.float32); return _cast(_conv(_conv(f,k,0),k,1),np.asarray(a).dtype)
def remap(a,mx,my,interp=1,borderMode=0,borderValue=0):
    a=np.asarray(a); mx=np.asarray(mx,np.float32); my=np.asarray(my,np.float32); H,W=a.shape[:2]; f=a.astype(np.float32)
    if interp==0: X=np.rint(mx).astype(int); Y=np.rint(my).astype(int); o=f[Y.clip(0,H-1),X.clip(0,W-1)]; out=(X<0)|(Y<0)|(X>=W)|(Y>=H)
    else:
        x0=np.floor(mx).astype(int); y0=np.floor(my).astype(int); fx=mx-x0; fy=my-y0; e=(lambda w:w[...,None]) if a.ndim==3 else (lambda w:w)
        if interp in(1,3): wt=lambda t:[1-t,t]; of=[0,1]
        else: wt=lambda t:[((-.5*t+1)*t-.5)*t,(1.5*t-2.5)*t*t+1,((-1.5*t+2)*t+.5)*t,(.5*t-.5)*t*t]; of=[-1,0,1,2]
        wx,wy=wt(fx),wt(fy); o=0
        for i,dy in enumerate(of):
            for j,dx in enumerate(of): o=o+f[(y0+dy).clip(0,H-1),(x0+dx).clip(0,W-1)]*e(wx[j]*wy[i])
        out=(mx<-.5)|(my<-.5)|(mx>W-.5)|(my>H-.5)
    if borderMode==0: o=np.where(out[...,None] if a.ndim==3 else out,np.asarray(borderValue,np.float32)[...,:3] if np.ndim(borderValue) else borderValue,o)
    return _cast(o,a.dtype)
def warpAffine(a,M,sz,flags=1,borderMode=0,borderValue=0):
    M=np.vstack([np.asarray(M,float),[0,0,1]]); I=np.linalg.inv(M); y,x=np.mgrid[0:sz[1],0:sz[0]].astype(np.float32); return remap(a,I[0,0]*x+I[0,1]*y+I[0,2],I[1,0]*x+I[1,1]*y+I[1,2],flags,1 if borderMode==2 else borderMode,borderValue)
def resize(a,sz,fx=None,fy=None,interpolation=1):
    a=np.asarray(a); H,W=a.shape[:2]; w,h=sz if sz else (int(round(W*fx)),int(round(H*fy)))
    if interpolation==3 and w<W:
        f=a.astype(np.float32)
        for ax,(n,m) in enumerate(((H,h),(W,w))):
            c=np.concatenate([np.zeros_like(np.take(f,[0],ax)),np.cumsum(f.astype(np.float64),ax)],ax); e=np.linspace(0,n,m+1); i=np.minimum(e.astype(int),n-1); t=(e-i).reshape([-1 if d==ax else 1 for d in range(f.ndim)]); v=np.take(c,i,ax)*(1-t)+np.take(c,i+1,ax)*t; f=(np.diff(v,axis=ax)/(n/m)).astype(np.float32)
        return _cast(f,a.dtype)
    y,x=np.mgrid[0:h,0:w].astype(np.float32); return remap(a,(x+.5)*W/w-.5,(y+.5)*H/h-.5,1 if interpolation==3 else interpolation,1)
def _label(m,conn8=True):
    H,W=m.shape; p=np.pad(m.astype(np.int8),((0,0),(1,1))); d=np.diff(p,axis=1); r,s=np.nonzero(d==1); _,e=np.nonzero(d==-1); par=list(range(len(r)))
    def fd(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    st=np.searchsorted(r,np.arange(H+1)); g=1 if conn8 else 0
    for y in range(1,H):
        i,j=st[y-1],st[y]; ie,je=st[y],st[y+1]
        while i<ie and j<je:
            if s[i]<e[j]+g and s[j]<e[i]+g:
                a,b=fd(i),fd(j)
                if a!=b: par[max(a,b)]=min(a,b)
            if e[i]<e[j]: i+=1
            else: j+=1
    root=np.array([fd(i) for i in range(len(r))],int); _,l=np.unique(root,return_inverse=True); lab=np.zeros((H,W),np.int32); q=np.zeros((H,W+1),np.int32); np.add.at(q,(r,s),l+1); np.add.at(q,(r,e),-(l+1)); return (l.max()+1 if len(l) else 0),np.cumsum(q,1)[:,:W]
def connectedComponentsWithStats(m):
    n,l=_label(np.asarray(m)>0); st=np.zeros((n+1,5),int); st[:,4]=np.bincount(l.ravel(),minlength=n+1); return n+1,l,st,None
def floodFill(a,mask,seed,val):
    _,l=_label(a==a[seed[1],seed[0]],False); a[l==l[seed[1],seed[0]]]=val
def _mm(a,k,it,F):
    im=Image.fromarray(np.asarray(a).astype(np.uint8))
    for _ in range(it): im=im.filter(F(k.shape[0]))
    return np.asarray(im).copy()
def dilate(a,k,iterations=1): return _mm(a,k,iterations,ImageFilter.MaxFilter)
def erode(a,k,iterations=1): return _mm(a,k,iterations,ImageFilter.MinFilter)
def morphologyEx(a,op,k): return dilate(erode(a,k),k)
def _draw(a,fn):
    if a.ndim==2: im=Image.fromarray(a); fn(ImageDraw.Draw(im),False)
    else: im=Image.fromarray(a.astype(np.uint8)); fn(ImageDraw.Draw(im),True)
    a[...]=np.asarray(im)
def _c(c,m): return tuple(int(v) for v in c) if m else (int(c) if not np.ndim(c) else int(c[0]))
def fillPoly(a,ps,c,lt=8): _draw(a,lambda d,m:[d.polygon([tuple(map(float,q)) for q in p],fill=_c(c,m)) for p in ps])
def polylines(a,ps,cl,c,th=1,lt=8): _draw(a,lambda d,m:[d.line([tuple(map(float,q)) for q in p],fill=_c(c,m),width=int(th),joint='curve') for p in ps])
def circle(a,o,r,c,th=1): _draw(a,lambda d,m:d.ellipse([o[0]-r,o[1]-r,o[0]+r,o[1]+r],outline=_c(c,m)))
def addWeighted(a,x,b,y,g): return _cast(a.astype(np.float32)*x+b.astype(np.float32)*y+g,a.dtype)
def merge(l): return np.stack(l,-1)
def cvtColor(a,code):
    f=a.astype(np.float32); b,g,r=f[...,0],f[...,1],f[...,2]
    if code==COLOR_BGR2GRAY: return _cast(.114*b+.587*g+.299*r,a.dtype)
    v=f[...,:3].max(-1); n=f[...,:3].min(-1); d=np.maximum(v-n,1e-6); h=np.where(v==r,(g-b)/d%6,np.where(v==g,(b-r)/d+2,(r-g)/d+4))*30*(v>n); return np.stack([h%180,np.where(v>0,(v-n)/np.maximum(v,1e-6)*255,0),v],-1).round().astype(np.uint8)
def seamlessClone(s,dst,mk,ctr,fl):
    h,w=mk.shape; x0=ctr[0]-w//2; y0=ctr[1]-h//2; out=dst.copy(); D=dst[y0:y0+h,x0:x0+w].astype(np.float32); S=s.astype(np.float32); m=mk>0; m[0]=m[-1]=False; m[:,0]=m[:,-1]=False
    d=D-S; e=np.where(m[...,None],0,d); wt=(~m).astype(np.float32); z=e.copy(); W=wt.copy()
    for sg in(2,4,8,16,32,64): b=GaussianBlur(e,(0,0),sg); q=GaussianBlur(wt,(0,0),sg); f=b/np.maximum(q,1e-5)[...,None]; n=(W<.5)&(q>.02); z[n]=f[n]; W[n]=1
    for _ in range(3000): a=(np.roll(z,1,0)+np.roll(z,-1,0)+np.roll(z,1,1)+np.roll(z,-1,1))/4; z[m]=a[m]
    out[y0:y0+h,x0:x0+w]=np.where(m[...,None],np.clip(S+z,0,255),D).astype(np.uint8); return out
