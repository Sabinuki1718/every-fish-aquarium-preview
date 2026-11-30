"""Cut the Tripo paired fins off, rotate/move them to the right place, reattach. Output final oriented GLB."""
import sys,os,numpy as np
sys.path.insert(0,sys.path[0])
from glbio import load
from glbwrite import normals_of
from finsel3 import select_fins3
from holefill import boundary_loops
from holefill2 import fill_flat
from finalize import orient,write
src,dst=sys.argv[1],sys.argv[2]
cfg={'pect':dict(root=(0.062,0.750,-0.020),pca=True,from_pelvic=True,main=(0,-1,-0.2),flare=12,op=0.3,rs=1.05,widen=1.35),'pelv':dict(root=(0.024,0.740,-0.080),ang=-70,op=1.0,rs=1.0,tilt=0)}
for a in sys.argv[3:]:
    k,v=a.split('=');part,key=k.split('.');cfg[part][key]=eval(v)
j,P,UV,I,img=load(src);N=normals_of(src)
s=select_fins3(P)
F=I[s[I].all(1)];c=P[F].mean(1)
keepT=I[~s[I].any(1)]
used=np.unique(keepT);rm=-np.ones(len(P),int);rm[used]=np.arange(len(used))
from flatten_stubs import flatten
um=np.zeros(len(P),bool);um[used]=True
P_f,moved=flatten(P,um)
key=np.round(P,5);_,wq=np.unique(key,axis=0,return_inverse=True);wq=wq.ravel()
for i in moved: P_f[wq==wq[i]]=P_f[i]
print('flattened verts',len(moved))
P=P_f
BP,BN,BU,BI=P[used],N[used],UV[used],rm[keepT]
Ls=[l for l in boundary_loops(BP,BI) if 0.7<BP[l,1].mean()<0.8 and abs(BP[l,0].mean())>0.02]
from earfill import fill_ear
inl=set(np.concatenate(Ls).tolist()) if Ls else set()
_TA=np.asarray(img.convert('RGB')).astype(float);_TH,_TW=_TA.shape[:2]
def _tex(uv): return _TA[np.clip((uv[:,1]*_TH).astype(int),0,_TH-1),np.clip((uv[:,0]*_TW).astype(int),0,_TW-1)]
def pick(L):
    cL=BP[L].mean(0);rad=np.linalg.norm(BP[L]-cL,axis=1).max()
    d=np.linalg.norm(BP-cL,axis=1);cand=np.where((d>rad)&(d<rad*2.5)&(BP[:,1]<cL[1]-rad*0.3))[0];cand=np.array([i for i in cand if i not in inl])
    cols=_tex(BU[cand]);lum=cols.mean(1);med=cols[lum>=np.percentile(lum,60)].mean(0);_MEDS.append(med)
    return np.array([-1.0,len(_MEDS)-1],np.float32)   # placeholder, remapped to the colour strip below
_MEDS=[]
nB=len(BP)
seedpos=np.concatenate([BP[l] for l in Ls]) if Ls else np.zeros((0,3))
BP,BN,BU,BI=fill_ear(BP,BN,BU,BI,Ls,pick)
# colour strip under the atlas for the patches
from PIL import Image as _Im
SH=64;_A2=np.zeros((_TH+SH,_TW,3));_A2[:_TH]=_TA
nstrip=max(1,len(_MEDS));sw=_TW//nstrip
print("patch colours",[np.round(m) for m in _MEDS])
for k,m in enumerate(_MEDS): _A2[_TH:,k*sw:(k+1)*sw]=m
img=_Im.fromarray(_A2.astype(np.uint8))
ph=BU[:,0]<0;idx=BU[ph,1].astype(int)
BU=BU.copy();BU[:,1]=BU[:,1]*_TH/(_TH+SH)
BU[ph,0]=(idx*sw+sw/2)/_TW;BU[ph,1]=(_TH+SH/2)/(_TH+SH)
UV=UV.copy();UV[:,1]=UV[:,1]*_TH/(_TH+SH)
from smooth import smooth_region
planes=[]
for L in Ls:
    Lp=BP[L];cL=Lp.mean(0);rad=np.linalg.norm(Lp-cL,axis=1).max()
    d=np.linalg.norm(BP[:nB]-cL,axis=1);ring=np.where((d>rad*0.9)&(d<rad*1.8))[0]
    ring=[i for i in ring if i not in inl]
    R=BP[ring];rc=R.mean(0);_,_,Vt=np.linalg.svd(R-rc);n=Vt[2]
    if np.dot(n,BN[ring].mean(0))<0: n=-n
    planes.append((rc,n,cL,rad))
def proj(i):
    for rc,n,cL,rad in planes:
        if np.linalg.norm(BP[i]-cL)<rad*1.05:
            BP[i]=BP[i]-np.dot(BP[i]-rc,n)*n;return n
    return None
kq=np.round(BP,5);_,wq3=np.unique(kq,axis=0,return_inverse=True);wq3=wq3.ravel()
patchN={}
loopw=set(wq3[list(inl)]) if inl else set()
for i in range(len(BP)):
    if i>=nB or wq3[i] in loopw:
        n=proj(i)
        if n is not None: patchN[i]=n
# normals of the new patch from geometry
fn=np.cross(BP[BI[:,1]]-BP[BI[:,0]],BP[BI[:,2]]-BP[BI[:,0]]);acc=np.zeros_like(BP)
for k in range(3): np.add.at(acc,BI[:,k],fn)
BN=BN.copy()
for i,n in patchN.items(): BN[i]=n
BI=BI.copy()
for t in range(len(BI)):
    a,b,c3=BI[t]
    if a>=nB and b>=nB and c3>=nB:
        fn=np.cross(BP[b]-BP[a],BP[c3]-BP[a])
        if np.dot(fn,BN[a])<0: BI[t]=[a,c3,b]
parts=[dict(name='body',P=BP,N=BN,UV=BU,I=BI)]
for nm,up in (('pect',True),('pelv',False)):
    PP=[];NN=[];UU=[];II=[];off=0
    for sx in (1,-1):
        src_up=up if not cfg[nm].get('from_pelvic') else False
        T=F[(np.sign(c[:,0])==sx)&((c[:,2]>-0.03)==src_up)];v=np.unique(T)
        d=np.hypot(P[v,0],P[v,2]+0.005);k=v[np.argsort(d)[:max(5,len(v)//12)]];root=P[k].mean(0)
        rel=P[v]-root;cur=np.degrees(np.arctan2(np.median(rel[:,2]),np.median(rel[:,0])))
        cur=np.degrees(np.median(np.arctan2(rel[:,2],rel[:,0])))
        if cfg[nm].get('pca'):
            Q=P[v]-root;cen=Q.mean(0);main=cen/np.linalg.norm(cen)
            _,_,Vt=np.linalg.svd(Q-cen);nrm=Vt[2];nrm=nrm-main*np.dot(nrm,main);nrm/=np.linalg.norm(nrm)
            tm=np.array(cfg[nm]['main'],float);tm/=np.linalg.norm(tm)
            fl=np.radians(cfg[nm]['flare']);tn=np.array([sx*np.cos(fl),0,0])+np.array([0,np.sin(fl)*abs(tm[2])*0,0])
            tn=np.array([sx*np.cos(fl),-np.sin(fl)*0.0,0.0]);tn=tn-tm*np.dot(tn,tm)
            # flare: trailing edge away from body -> rotate main slightly outward
            tm2=tm*np.cos(fl)+np.array([sx,0,0])*np.sin(fl);tm2/=np.linalg.norm(tm2)
            tn=tn-tm2*np.dot(tn,tm2);tn/=np.linalg.norm(tn)
            if np.dot(nrm,np.array([sx,0,0]))<0: nrm=-nrm
            B0=np.stack([main,nrm,np.cross(main,nrm)],1);B1=np.stack([tm2,tn,np.cross(tm2,tn)],1);Rm=B1@B0.T
            nr=np.array(cfg[nm]['root'],float);nr[0]*=sx
            q=(Rm@Q.T).T*cfg[nm]['rs']
            wd=np.cross(tm2,tn);ws=cfg[nm].get('widen',1.0)
            q=q+np.outer(q@wd,wd)*(ws-1)
            Pv=q+nr;Nv=(Rm@N[v].T).T
            mp=-np.ones(len(P),int);mp[v]=np.arange(len(v))+off
            PP.append(Pv);NN.append(Nv);UU.append(UV[v]);II.append(mp[T]);off+=len(v);continue
        tgt=cfg[nm]['ang'] if sx>0 else 180-cfg[nm]['ang']
        if sx<0 and tgt>180: tgt-=360
        th=np.radians(tgt-cur);cs,sn=np.cos(th),np.sin(th)
        def R(q):
            x,z=q[:,0],q[:,2];return np.stack([x*cs-z*sn,q[:,1],x*sn+z*cs],1)
        nr=np.array(cfg[nm]['root'],float);nr[0]*=sx
        q=R(rel);q[:,[0,2]]*=cfg[nm]['rs']
        t=np.radians(cfg[nm]['tilt']);ct,st=np.cos(t),np.sin(t)
        def Tl(a):  # rotate in the y-z plane: downward (-z) tilts toward backward (-y)
            y,z=a[:,1].copy(),a[:,2].copy();a=a.copy();a[:,1]=y*ct+z*st;a[:,2]=-y*st+z*ct;return a
        q=Tl(q);Pv=q+nr;Nv=Tl(R(N[v]))
        mp=-np.ones(len(P),int);mp[v]=np.arange(len(v))+off
        PP.append(Pv);NN.append(Nv);UU.append(UV[v]);II.append(mp[T]);off+=len(v)
    parts.append(dict(name={'pect':'pectoral_fins','pelv':'pelvic_fins'}[nm],P=np.concatenate(PP),N=np.concatenate(NN),UV=np.concatenate(UU),I=np.concatenate(II),opacity=cfg[nm]['op'],tint=cfg[nm].get('tint')))
allP=np.concatenate([p['P'] for p in parts]);_,cc,sc=orient(allP,0.10)
for p in parts:
    p['P']=(orient(p['P'],1)[0]-cc)*sc;p['N']=orient(p['N'],1)[0]
write(dst,parts,img,{'name':'amblyeleotris-diagonalis','extras':{'species':'Amblyeleotris diagonalis','name_ja':'ハチマキダテハゼ','total_length_m':0.10,'note':'Tripo原本の対鰭を切り出して位置・角度を調整し再接続'}})
print('ok')
