"""メッシュ・リグ・GLB"""
import numpy as np, json, struct, cv2
from fg import Fish,sst,K,SC
OY=430.
def nrm(P,f):
    n=np.zeros_like(P); q=np.cross(P[f[:,1]]-P[f[:,0]],P[f[:,2]]-P[f[:,0]])
    for k in range(3): np.add.at(n,f[:,k],q)
    return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
def gridn(P):
    a=np.roll(P,-1,1)-np.roll(P,1,1); b=np.gradient(P,axis=0); n=np.cross(a,b); return n/np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-12)
class Model:
    def __init__(s,f,lite=False):
        s.f=f; c=f.c; s.lite=lite; s.OX=f.X0+(f.X1-f.X0)*.46; s.LQ=2. if lite else 1.; s.body(); s.bones(); s.eyes(); s.eyefix(); s.fins(); s.gills()
    def W3(s,X,y,x): X,y,x=np.broadcast_arrays(np.asarray(X,float),np.asarray(y,float),np.asarray(x,float)); return np.stack([X*K,(OY-y)*K,(s.OX-x)*K],-1)
    # ---------- 体 ----------
    def body(s):
        f=s.f; c=f.c; X0,X1=f.X0,f.X1; g=np.linspace(X0+.25,X1-.05,6000); sp=np.interp(g,[X0,X0+11,X0+36,X0+71,X0+141,X0+251,X1-116,X1-36,X1-8,X1],[.8,1.4,2.2,3.2,4.6,7,8,5,2.2,1.])*s.LQ
        if f.mA>X0+25: sp=np.where(g<f.mA+4,np.minimum(sp,1.9*s.LQ),sp)
        if hasattr(f,'G'): sp=np.minimum(sp,np.maximum(f.c.get('ringarc',3.)*f.k/np.interp(g,f.G['xs'],f.G['sx']),.16))
        cu=np.r_[0,np.cumsum((g[1]-g[0])/sp[1:])]; NS=int(round(cu[-1])); xs=np.interp(np.linspace(0,cu[-1],NS+1),cu,g); M=22 if s.lite else c.get('ringM',44); Xs,Ys,Yi,Vv=[np.empty((NS+1,M+1)) for _ in range(4)]; tj=np.linspace(-1,1,M+1); cy=np.empty((NS+1,1))
        for i,x in enumerate(xs):
            p,V,yi,_,_=f.ringmap(x); k=1-sst(f.mC-c.get('ringpre',0),f.mC+c.get('ringfade',45),x); pm=np.clip(np.interp(-float(f.my(min(x,f.mC))),-yi,p),-1.,1.)*k; al=1-.68*k; e=al*np.abs(tj)+(1-al)*np.abs(tj)**3; ph=np.where(tj<0,pm-(pm+np.pi/2)*e,pm+(np.pi/2-pm)*e)
            Xs[i],Ys[i],cy[i]=f.ring(x,ph); Vv[i]=np.interp(ph,p,V); Yi[i]=np.interp(ph,p,yi)
        Xg=np.repeat(xs[:,None],M+1,1); s.xs,s.Xs,s.Ys,s.Yi=xs,Xs.copy(),Ys.copy(),Yi; D=np.zeros_like(Xs); Z=Xg.copy(); r=np.hypot(Xs,Ys-cy)+1e-6
        dy=Yi-f.my(Xg); sg=np.maximum(f.ms(Xg),1.6); m=np.exp(-np.abs(dy/sg)**4)*f.mu(Xg); Z+=np.maximum(0,f.mA-Xg)*m*.92      # 口の開き
        D+=f.c['mouth'].get('crease',2.8)*np.exp(-(dy/np.maximum(sg*.8,2.4))**2)*sst(f.mA-12,f.mA,Xg)*(1-sst(f.mC-4,f.mC+7,Xg))
        op=f.op(Yi); d=Xg-op; g_=sst(f.opr[0]-2,f.opr[0]+20,Yi)*(1-sst(f.opr[1]-14,f.opr[1]+4,Yi)); a=f.c.get('opamp',1.); D+=a*(-2.4*g_*np.where(d<0,np.exp(-(d/42)**2),0)+2.6*g_*np.where(d>=0,np.exp(-(d/13)**2),0))
        re=f.eye_r(Xg,Vv,Yi); D+=.27*f.ER*(1-(sst(.66,1.0,re) if f.eyearc else sst(.68,.97,re)))-1.1*np.exp(-((re-1.16)/.15)**2)
        Xb=Xs-D*Xs/r; Yb=Ys-D*(Ys-cy)/r; R=2*M; j=np.r_[np.arange(0,M+1),np.arange(M-1,0,-1)]; sgn=np.r_[np.ones(M+1),-np.ones(M-1)]
        if c.get('wen'):                                                                 # 肉瘤: 大きな塊(球のふくらみ)→細かい粒
            from scipy.ndimage import map_coordinates; w=c['wen']
            for lx,ly,lX,Rl in w.get('lobes',[]):
                (cx_,cy_),=f.PL([(lx,ly)]); lX=lX*f.k; ra=[z*f.k for z in(Rl if isinstance(Rl,tuple) else (Rl,)*3)]; v=np.stack([Xb-lX,Yb-cy_,Z-cx_]); d=np.sqrt((v[0]/ra[2])**2+(v[1]/ra[1])**2+(v[2]/ra[0])**2)+1e-6; q=w.get('soft',5.)/np.mean(ra); d2=1+q*np.logaddexp(0,(d-1)/q); m_=np.where(d<1+8*q,d2/d,1); Xb,Yb,Z=lX+v[0]*m_,cy_+v[1]*m_,cx_+v[2]*m_; Xb=np.maximum(Xb,0); Xb[:,0]=0; Xb[:,-1]=0
            from scipy.ndimage import gaussian_filter1d as g1; far=np.stack([Xs-D*Xs/r,Ys-D*(Ys-cy)/r,Xg+(Z-Xg)*0]); ln=w.get('smooth',0)*f.k                 # 塊どうしの重なりをならす(実寸で)
            Vk=Vv.copy()
            if ln:
                a=[Xb,Yb,Z,Vk]
                for it in range(w.get('it',3)):
                    p0=np.stack(a[:3]); sl=np.r_[0,np.cumsum(np.maximum(np.median(np.sqrt((np.diff(p0,axis=1)**2).sum(0)),1),.05))]; q=np.linspace(0,sl[-1],1400); ii=np.interp(q,sl,np.arange(NS+1)); lo=ii.astype(int).clip(0,NS-1); fr=(ii-lo)[:,None]; bk=np.interp(sl,q,np.arange(1400)); bl=bk.astype(int).clip(0,1398); bf=(bk-bl)[:,None]; wt=(1-sst(float(f.X(470)),float(f.X(540)),xs))[:,None]*sst(1.2,2.2,re)*(1-(1-sst(32*f.k,50*f.k,Xb))*(1-sst(12,28,np.abs(dy)))*(1-sst(f.mC,f.mC+30,Xg)))
                    for n_ in range(4): A=a[n_]; B_=A[lo]*(1-fr)+A[lo+1]*fr; B_=g1(B_,ln/(q[1]-q[0]),axis=0,mode='nearest'); B_=B_[bl]*(1-bf)+B_[bl+1]*bf; ext=np.concatenate([(-1 if n_==0 or(n_==3 and Vv[0,0]<.5) else 1)*B_[:,1:9][:,::-1],B_,(-1 if n_ in(0,3) else 1)*B_[:,-9:-1][:,::-1]+(2*Vv[0,-1] if n_==3 else 0)],1); B_=g1(ext,ln/(f.k*3.),axis=1)[:,8:-8]; a[n_]=A*(1-wt)+B_*wt
                    a[0][:,0]=0; a[0][:,-1]=0; a[3][:,0]=Vv[:,0]; a[3][:,-1]=Vv[:,-1]
                Xb,Yb,Z,Vk=a
            H=cv2.GaussianBlur(f.wen(),(0,0),w.get('blur',8.)).astype(float); W=map_coordinates(H,[(Yi-f.yo)*2-.5,Xg*2-.5],order=3,mode='nearest')
            if w.get('graft'): gw,gx_,gy_=f.graft(Xg,Vv); W=W*(1-gw)+map_coordinates(H,[gy_,gx_],order=3,mode='nearest')*gw
            P=s.W3(Xb[:,j]*sgn,Yb[:,j],Z[:,j]); N=gridn(P); N=-N if N[NS//2,M//2,0]<0 else N; N[0]=[0,0,1]
            if c.get('photo'):
                if not hasattr(f,'G'):
                    q=np.linspace(0,1,300); rg=lambda A:np.stack([np.interp(q,Vk[i],A[i]) if Vk[i,-1]>Vk[i,0] else np.interp(q,Vk[i,::-1],A[i,::-1]) for i in range(NS+1)]); oy=float(f.Y(0)); ox=float(f.X(0)); g=dict(xs=xs,X=rg(Xb)/f.k,y=(rg(Yb)-oy)/f.k,z=(rg(Z)-ox)/f.k,nx=rg(N[:,:M+1,0]),ny=rg(N[:,:M+1,1]),nz=rg(N[:,:M+1,2])); dl=lambda ax,h:np.sqrt(sum(np.gradient(g[n],axis=ax)**2 for n in('X','y','z')))*f.k/h; g['lx']=cv2.GaussianBlur(dl(0,1.)/np.gradient(xs)[:,None],(0,0),2); g['lv']=cv2.GaussianBlur(dl(1,1/299.),(0,0),2); g['sx']=np.maximum(cv2.GaussianBlur(np.percentile(g['lx'],80,axis=1)[:,None],(1,0),0,sigmaY=3)[:,0] if False else np.percentile(g['lx'],80,axis=1),1.)
                    q_=np.linspace(X0,X1,4000); de=np.interp(q_,xs,g['sx'])*(1+.5*(1-sst(float(f.X(430)),float(f.X(560)),q_))); de=cv2.GaussianBlur(de.astype(np.float32)[None],(0,0),5,borderType=cv2.BORDER_REPLICATE)[0]; uu=np.r_[0,np.cumsum((de[1:]+de[:-1])/2)]; g['ux'],g['uu']=q_,uu/uu[-1]; y0=g['y'].min(); nr=np.full((int((g['y'].max()-y0)/3)+2,int(g['X'].max()/3)+2),1e4); from scipy.ndimage import zoom,minimum_filter
                    a_,b_,c_=[zoom(g[n],(3,2),order=1) for n in('X','y','z')]; np.minimum.at(nr,(np.round((b_-y0)/3).astype(int).clip(0,nr.shape[0]-1),np.round(a_/3).astype(int).clip(0,nr.shape[1]-1)),c_); nr=np.where(nr>9e3,minimum_filter(nr,3),nr); g.update(near=nr,y0=y0); f.G=g
                W=f.photo_h(Xg,Vk,W*.5,w.get('pblur',9.))
            W=W*sst(f.X0+1,f.X0+10,Xg); Wm=w.get('m',3.)*W; Xb=Xb+N[:,:M+1,0]*Wm; Yb=Yb-N[:,:M+1,1]*Wm; Z=Z-N[:,:M+1,2]*Wm; Xb=np.maximum(Xb,0); Xb[:,0]=0; Xb[:,-1]=0
        P=s.W3(Xb[:,j]*sgn,Yb[:,j],Z[:,j]); N=gridn(P); N=-N if N[NS//2,M//2,0]<0 else N; N[0]=[0,0,1]; N[-3:]=N[-4]; U=f.uofx(Xg); uv=np.stack([U[:,j],1-(Vk if c.get('wen') else Vv)[:,j]],-1); F=[]
        for i in range(NS): a=i*R+np.arange(R); b=i*R+(np.arange(R)+1)%R; F+=[np.stack([a,b,b+R],1),np.stack([a,b+R,a+R],1)]
        nv=len(P)*R; F+=[np.stack([np.full(R,nv),(np.arange(R)+1)%R,np.arange(R)],1),np.stack([np.full(R,nv+1),NS*R+np.arange(R),NS*R+(np.arange(R)+1)%R],1)]; F=np.concatenate(F)
        VP=np.concatenate([P.reshape(-1,3),[P[0].mean(0)+[0,0,.0003],P[-1].mean(0)-[0,0,.0006]]]); VN=np.concatenate([N.reshape(-1,3),[[0,0,1],[0,0,-1]]]); VT=np.concatenate([uv.reshape(-1,2),[[.001,.5],[.999,.5]]])
        # 口の中の面は、口内色の一点を使う（試作で追加。画像の端の色が筋になって混ざるのを防ぐ）
        ln=np.linalg.norm(VN,axis=1); VN=np.where((ln<.5)[:,None],np.array([0,0,1.]),VN)
        o=lambda F:(np.cross(VP[F[:,1]]-VP[F[:,0]],VP[F[:,2]]-VP[F[:,0]])*VN[F].mean(1)).sum(1); F=F[:,::-1] if np.median(o(F))<0 else F
        s.VX=np.r_[Xg[:,j].ravel(),X0,X1]; s.VY=np.r_[Yi[:,j].ravel(),f.my(X0) if f.mt else Yi[0].mean(),OY]
        mm_=sst(.05,.5,np.r_[(m*(Xg<f.mA+3))[:,j].ravel(),f.mt,0])[:,None]; VN=VN*(1-.8*mm_)+np.array([0,0,1.])*.8*mm_; VN/=np.linalg.norm(VN,axis=1,keepdims=True)   # 口の中は法線をならす
        x_=f.X0+7. if f.mt else float(f.X(c['mouth']['under']))+6.; i_=np.argmin(abs(xs-x_)); q_=sst(.25,.6,np.r_[(m*(Xg<f.mA+1))[:,j].ravel(),f.mt,0]); VT=VT.copy(); c_=[float(np.atleast_1d(f.uofx(np.array([xs[i_]])))[0]),1-np.interp(-float(f.my(xs[i_])),-Yi[i_],Vv[i_])]; VT=VT*(1-q_[:,None])+np.array(c_)*q_[:,None]   # 口の中は口内色へ寄せる
        VT[:,0]=np.clip(VT[:,0],.0012,.9988); s.B=[VP,VN,VT,F]
    def surf(s,x,y):
        i=np.clip(np.interp(x,s.xs,np.arange(len(s.xs))),0,len(s.xs)-1.001); j=int(i); w=i-j; g=lambda A:np.interp(-y,-s.Yi[j],A[j])*(1-w)+np.interp(-y,-s.Yi[j+1],A[j+1])*w; return g(s.Xs),g(s.Ys)
    # ---------- 目 ----------
    def eyefix(s):
        e=s.f.c.get('eyeout',0)*s.f.k*K
        for q in s.eyesP:
            if e: q[0][:,0]+=e*np.sign(q[0][:,0].mean())
    def eyes(s):
        f=s.f; NR,NA=(7,28) if s.lite else (16,56); th=np.linspace(0,2*np.pi,NA,endpoint=False); ER=f.ER; 
        def at(x,a): V,y=f.rt(x); return s.surf(x,float(np.interp(a/np.interp(x,f.SX,f.ARC),V,y)))              # 弧の位置から
        if f.eyearc: rx=np.array([at(f.EX+ER*np.cos(t),f.arcI(f.EX+ER*np.cos(t),f.eref)+f.ec-ER*np.sin(t)) for t in th]); c0=at(f.EX,f.arcI(f.EX,f.eref)+f.ec)
        else: rx=np.array([s.surf(f.EX+ER*np.cos(t),f.EY+ER*np.sin(t)) for t in th]); c0=s.surf(f.EX,f.EY)
        if f.c.get('dome'):                                                              # 頭から突き出た眼球: 側面図をそのまま横から投影
            Xc,Ra=[v*f.k for v in f.c['dome']]; hd=s.one('Head'); out=[]; NR=2*NR
            for sd in(1,-1):
                a=np.linspace(0,np.pi*.93,NR+1)[:,None]; cs,sn=np.cos(a),np.sin(a); c,w=np.cos(th)[None],np.sin(th)[None]; X=np.broadcast_to(Xc+Ra*cs,(NR+1,NA)); P=s.W3(X*sd,f.EY+ER*sn*w,f.EX+ER*sn*c); n=np.stack(np.broadcast_arrays(cs/Ra*sd,-sn*w/ER,-sn*c/ER),-1); n=n/np.linalg.norm(n,axis=-1,keepdims=True); r=np.where(a<np.pi/2,sn,.90); r=np.minimum(r,.90+.02*sn); T=np.stack(np.broadcast_arrays(.5+.5*r*c/1.04,.5+.5*r*w/1.04),-1); F=[]
                for i in range(NR): q=i*NA+np.arange(NA); b=i*NA+(np.arange(NA)+1)%NA; F+=[np.stack([q,b,b+NA],1),np.stack([q,b+NA,q+NA],1)]
                F=np.concatenate(F); p=P.reshape(-1,3); n=n.reshape(-1,3); fn=np.cross(p[F[:,1]]-p[F[:,0]],p[F[:,2]]-p[F[:,0]]); k=np.linalg.norm(fn,axis=1)>1e-13; F=F[k]; F=F[:,::-1] if np.median((fn[k]*n[F[:,0]]).sum(1))<0 else F; out.append([p,n,T.reshape(-1,2),F,np.tile(hd,(len(p),1))])
            s.eyesP=out; return
        h=ER/41.5; apex=max(c0[0],rx[:,0].mean())+7.*h*f.c.get('bulge',1.); out=[]
        cyy=float(rx[:,1].mean()); hd=s.one('Head')
        for sd in(1,-1):
            P=[];T=[]
            for k in range(NR+1):
                r=np.sin(k/NR*np.pi/2)**.9 if k else 0; q=1-(1-np.sqrt(np.clip(1-r*r*.96,0,1)))/(1-np.sqrt(.04)); X=(rx[:,0]-(-1.3 if f.eyearc else 2.)*h)*(1-q)+apex*q+1.6*h*np.exp(-(r/.42)**4)
                P.append(s.W3(X*sd,cyy+(rx[:,1]-cyy)*r,f.EX+ER*r*np.cos(th))); T.append(np.stack([.5+.5*r*np.cos(th)/1.04,.5+.5*r*np.sin(th)/1.04],-1))
            P=np.array(P);T=np.array(T); n=gridn(P); n=-n if n[NR//2,:,0].mean()*sd<0 else n; n[0]=n[1].mean(0); F=[]
            for i in range(NR): a=i*NA+np.arange(NA); b=i*NA+(np.arange(NA)+1)%NA; F+=[np.stack([a,b,b+NA],1),np.stack([a,b+NA,a+NA],1)]
            F=np.concatenate(F); p=P.reshape(-1,3); n=n.reshape(-1,3); fn=np.cross(p[F[:,1]]-p[F[:,0]],p[F[:,2]]-p[F[:,0]]); F=F[np.linalg.norm(fn,axis=1)>1e-13]; fn=np.cross(p[F[:,1]]-p[F[:,0]],p[F[:,2]]-p[F[:,0]]); F=F[:,::-1] if np.median((fn*n[F[:,0]]).sum(1))<0 else F
            out.append([p,n,T.reshape(-1,2),F,np.tile(hd,(len(p),1))])
        s.eyesP=out
    # ---------- 骨 ----------
    def bones(s):
        f=s.f; c=f.c; X0,X1=f.X0,f.X1; L=X1-X0; TT=float(f.X(c['tailtip'])); s.tt=TT; B=[]; xx=lambda r:X0+L*r; yc=lambda x:float(f.ring(x,np.array([0.]))[2]); add=lambda n,p,x,y,X=0.:B.append((n,p,float(x),float(y),float(X)))
        SP=[xx(r) for r in(.375,.476,.567,.652,.732,.807,.876,.94)]; add('Root',None,SP[0],OY); add('Head','Root',xx(.236),yc(xx(.236))); ln=f.mC+ (12 if f.mA<X0+40 else 6); add('Jaw','Head',ln,float(f.my(f.mC)))
        p='Root'
        for i,x in enumerate(SP[1:],1): add(f'Spine{i}',p,x,yc(x)); p=f'Spine{i}'
        tl=[X1-11,X1+(TT-X1)*.36,X1+(TT-X1)*.70]; ye=(np.interp(X1-14,f.PX,f.PT)+np.interp(X1-14,f.PX,f.PB))/2; add('Tail1',p,tl[0],ye); add('Tail2','Tail1',tl[1],ye); add('Tail3','Tail2',tl[2],ye)
        s.SP=SP; s.tl=tl; s.jt=[xx(.305)]+SP[1:]+tl; s.wid=[L*.085]+[L*.052]*7+[L*.032,(TT-X1)*.22,(TT-X1)*.22]; s.chain=['Head','Root']+[f'Spine{i}' for i in range(1,8)]+['Tail1','Tail2','Tail3']
        near=lambda x:s.chain[max(1,int(np.searchsorted(np.array(s.jt[1:]),x))+1)]; s.finp={}
        for q in c['fins']:
            if q.get('bone'):
                e0,e1=f.X(q['embed'][0]),f.X(q['embed'][1]); xm=float(e0*.62+e1*.38); pr=f.PT if q['kind']=='top' else f.PB; add(q['bone'],near(xm),xm,np.interp(xm,f.PX,pr)); s.finp[q['n']]=(q['bone'],xm)
        pc=c['pect']; bx,by=float(f.X(pc['base'][0])),float(f.Y(pc['base'][1])); sx,sy=s.surf(bx,by); s.pec=(bx,sy,sx-1.5); Ad=np.array(pc['Ad'],float); Ad/=np.linalg.norm(Ad); pl=pc['len']*f.k; pv=([q for q in c['fins'] if q['n']=='pelvic']+[None])[0]; s.pel=None if pv is None else (float(f.X(pv['base'][0])),float(f.Y(pv['base'][1])),pv['lat']*f.k)
        for sd,n in((1,'L'),(-1,'R')):
            add('PectoralFin_'+n,'Head',bx,sy,s.pec[2]*sd); a=pl*.42; add('PectoralFin2_'+n,'PectoralFin_'+n,bx-Ad[2]*a,sy-Ad[1]*a,(s.pec[2]+Ad[0]*a)*sd)
            if s.pel: add('PelvicFin_'+n,near(s.pel[0]),s.pel[0],s.pel[1],s.pel[2]*sd)
        if c.get('tubes'):
            q=c['tubes'][0]['pts'][0]; 
            for sd,n in((1,'L'),(-1,'R')): add('Barbel_'+n,'Jaw',f.X(q[0]),f.Y(q[1]),q[2]*f.k*sd)
        if c.get('rig',{}).get('sword'):
            p='Tail2'
            for i,(x,y) in enumerate(c['rig']['sword'],1): add(f'Sword{i}',p,f.X(x),f.Y(y)); p=f'Sword{i}'
        if c.get('twin'):
            for sd,n in((1,'L'),(-1,'R')): add('TailFin_'+n,'Tail1',f.X(c['twin'][0]),f.Y(c['twin'][1]),4*sd)
        for q in c['fins']:                                                              # 長いひれの先: 遅れてなびく骨
            for i,(x,y) in enumerate(q.get('tips',[]),1): add(f"{q['n'].capitalize()}Tip{i}",'Tail2' if q['kind']=='caudal' else q['bone'],f.X(x),f.Y(y))
        if c.get('gill'):
            hx,hy=f.PL([c['gill']['pivot']])[0]; X_=s.surf(hx,hy)[0]
            for sd,n in((1,'L'),(-1,'R')): add('Operculum_'+n,'Head',hx,hy,X_*sd); add('GillMembrane_'+n,'Head',hx,hy,X_*sd)
        if c.get('ovi'):                                                                 # 産卵管（試作で追加）
            q=c['ovi']['pts']; add('Ovipositor1',near(float(f.X(q[0][0]))),f.X(q[0][0]),f.Y(q[0][1])); [add(f'Ovipositor{i+2}',f'Ovipositor{i+1}',f.X(a),f.Y(b)) for i,(a,b) in enumerate(c['ovi']['joints'])]
        if c.get('belly'): q=c['belly']; add('Belly','Root',f.X(q[0]),f.Y(q[1]))
        s.bn=B; s.ID={b[0]:i for i,b in enumerate(B)}; s.bp=np.array([[b[4]*K,(OY-b[3])*K,(s.OX-b[2])*K] for b in B]); VX,VY=s.VX,s.VY; w=s.spw(VX); jm=(1-sst(f.mC-2,f.mC+22,VX))*(1 if 'jawX' not in f.c else 1-sst(f.c['jawX'][0]*f.k,f.c['jawX'][1]*f.k,np.abs(s.B[0][:,0])/K))*sst(0,5,VY-f.my(VX)-.6); w=s.mix(w,'Jaw',jm)
        if c.get('jawclose'):                                                            # 画像で開いた口を閉じ、閉じた形を基本姿勢にする（試作で追加）
            g_=f.ms(VX); lo_=np.clip((VY-(f.my(VX)-g_*.92))/(1.84*g_),0,1); up_=c['jawclose']*1.84*g_*lo_*f.mu(VX)*(1-sst(f.mC-6,f.mC+16,VX))*(1-sst(60*f.k,110*f.k,VY-f.my(VX))); q_=s.B[0].copy(); q_[:,1]+=up_*K; s.B[0]=q_   # 下唇を上唇の線まで持ち上げる
        if c.get('belly'): q=c['belly']; e=np.hypot((VX-float(f.X(q[0])))/(q[2]*f.k),np.maximum(VY-float(f.Y(q[1])),0)*0); w=s.mix(w,'Belly',(1-sst(.35,1.,e))*sst(float(f.Y(q[3])),float(f.Y(q[4])),VY))
        s.B.append(w)
    def one(s,n): v=np.zeros(len(s.bn)); v[s.ID[n]]=1; return v
    def spw(s,x):
        x=np.asarray(x,float); w=np.zeros((len(x),len(s.bn))); cu=[np.ones(len(x))]+[sst(j-d/2,j+d/2,x) for j,d in zip(s.jt,s.wid)]+[np.zeros(len(x))]
        for i,n in enumerate(s.chain): w[:,s.ID[n]]=cu[i]-cu[i+1]
        return w
    def mix(s,w,n,a): w=w*(1-a[:,None]); w[:,s.ID[n]]+=a; return w
    # ---------- ひれ ----------
    def grid(s,n,step):
        f=s.f; x0,y0,x1,y1,ax,ay=f.ar[n]; step*=1.9 if s.lite else 1; w,h=int((x1-x0)*SC),int((y1-y0)*SC); al=cv2.dilate(f.at[ay:ay+h,ax:ax+w,3],np.ones((9,9),np.uint8)); nx,ny=int(np.ceil((x1-x0-1)/step)),int(np.ceil((y1-y0-1)/step)); gx=np.linspace(x0+.3,x1-.3,nx+1); gy=np.linspace(y0+.3,y1-.3,ny+1); vid={};P=[];F=[]
        def v(i,j):
            if (i,j) not in vid: vid[i,j]=len(P); P.append((gx[i],gy[j]))
            return vid[i,j]
        for i in range(nx):
            for j in range(ny):
                if al[int((gy[j]-y0)*SC):int((gy[j+1]-y0)*SC)+1,int((gx[i]-x0)*SC):int((gx[i+1]-x0)*SC)+1].max()<8: continue
                q=[v(i,j),v(i+1,j),v(i+1,j+1),v(i,j+1)]; F+=[(q[0],q[1],q[2]),(q[0],q[2],q[3])] if (i+j)%2 else [(q[0],q[1],q[3]),(q[1],q[2],q[3])]
        P=np.array(P); return P,np.stack([(ax+(P[:,0]-x0)*SC)/f.at.shape[1],(ay+(P[:,1]-y0)*SC)/f.at.shape[0]],-1),np.array(F)
    def fins(s):
        f=s.f; c=f.c; out=[]
        def add(P,uv,F,w,flip=False): F=F[:,::-1] if flip else F; out.append([P,nrm(P,F),uv,F,w])
        for q in c['fins']:
            n=q['n']
            if n=='pectoral': continue
            P,uv,F=s.grid(n,9 if n=='caudal' else 8 if q['kind']!='pair' else 7); x,y=P[:,0],P[:,1]
            if q['kind'] in('top','bot'):
                e0,e1=float(f.X(q['embed'][0])),float(f.X(q['embed'][1])); pr=f.PT if q['kind']=='top' else f.PB; dd=np.maximum(0,(np.interp(np.clip(x,e0,e1),f.PX,pr)-y)*(1 if q['kind']=='top' else -1)); H=max(dd.max(),1); b=q.get('bend',2); L=e1-e0
                X=b*np.sin((x-e0)/L*5.2+1)*dd/H*(1 if q['kind']=='top' else -1); w=s.mix(s.spw(np.clip(x-dd*q.get('lag',.40),e0,e1)),q['bone'],sst(2,min(70,H*.7),dd)*q.get('fw',.8))
                if q.get('twin'):                                                        # 左右2枚のしりびれ
                    for sd in(1,-1): add(s.W3(sd*(q['twin'][0]*f.k+dd*np.tan(np.radians(q['twin'][1])))+X*.5,y,x),uv,F,w,sd<0)
                    continue
                w=s.tipw(w,q,x-dd*q.get('lag',.40),q.get('tw',.85)*sst(.25,.85,dd/H)) if q.get('tips') else w
                add(s.W3(X,y,x),uv,F,w)
            elif q['kind']=='caudal':
                ye=s.bn[s.ID['Tail1']][3]; Lc=s.tt-f.X1; dd=np.maximum(0,x-f.X1+20); yy=(y-ye)/(Lc*.75); w=s.spw(np.minimum(x,s.tt)); X=4.5*np.sin(np.clip(yy,-1.2,1.2)*3.)*np.minimum(dd/Lc,1.1)**1.3+1.1*np.sin(yy*9+dd/60)*np.minimum(dd/Lc,1)
                if 'Sword1' in s.ID:                                                     # 剣: 尾びれ下葉の伸長部
                    p1,p2=[f.PL([a])[0] for a in c['rig']['sword']]; base=f.PL([c['rig'].get('swordbase',(790,500))])[0]; dr=(p2-base)/np.linalg.norm(p2-base); t=(P-base)@dr; perp=np.abs((P-base)@np.array([-dr[1],dr[0]])); t1=(p1-base)@dr; t2=(p2-base)@dr; perp=perp if 'swordtip' not in c['rig'] else np.where(t>t2,np.abs((P-p2)@(lambda v:np.array([-v[1],v[0]])/np.linalg.norm(v))(f.PL([c['rig']['swordtip']])[0]-p2)),perp); near=(1-sst(26,52,perp-0))*sst(t1-55,t1+10,t); w=s.mix(w,'Sword1',near); w=s.mix(w,'Sword2',near*sst(t2-45,t2+45,t)); X=X*(1-near)
                if c.get('twin'):                                                        # 双尾: 上葉は寄り、下葉は左右へ開く
                    if c.get('flat'):                                                    # 平付け: 尾筒の端を取り巻くように付き、水平に開く
                        q_=c['flat']; bx,by=f.PL([q_['base']])[0]; dx,dy=x-bx,y-by; r=np.hypot(dx,dy); ph=np.degrees(np.arctan2(dy,dx)); I=lambda k:np.interp(ph,q_['phi'],q_[k]); be,az=np.radians(I('beta')),np.radians(I('az')); el=np.radians(I('el')); ext=np.maximum(0,r-I('rin')*f.k)*I('len'); rr=ext/Lc; cx=float(f.X(q_['cx'])); rx,rX=[v*f.k for v in q_['ell']]
                        xn=cx+rx*np.cos(be)+ext*np.cos(az)*np.cos(el); X=q_.get('gap',2.)+rX*np.sin(be)+ext*np.sin(az)*np.cos(el); yn=by+q_.get('sag',0.)*f.k*np.sin(be)-ext*np.sin(el)+q_.get('droop',10.)*rr**2*f.k+q_.get('rip',3.)*np.sin(np.degrees(az)/90*np.pi*3+.6)*np.minimum(rr,1.1)**1.5; w=s.spw(np.clip(xn,f.X1-90,s.tt)); e=.75*sst(8,90,ext)
                        for sd,m in((1,'L'),(-1,'R')): add(s.W3(X*sd,yn,xn),uv,F,s.mix(w,'TailFin_'+m,e),sd<0)
                        continue
                    bx,by=f.PL([c['twin'][:2]])[0]; r=np.hypot(np.maximum(x-bx,0)+np.minimum(x-bx,0)*.3,y-by); a0,a1=c['twin'][2:4]; ex=np.maximum(0,r-c['twin'][4]*f.k); v=sst(y.min()+20,y.max()-60,y); an=np.radians(a0+(a1-a0)*v); XX=3+ex*np.tan(an)*(1-.12*ex/Lc)+2.2*np.sin(v*14)*np.minimum(ex/Lc,1)
                    for sd,m in((1,'L'),(-1,'R')): add(s.W3(XX*sd,y,x),uv,F,s.mix(w,'TailFin_'+m,.75*sst(0,70,ex)),sd<0)
                    continue
                w=s.tipw(w,q,y,q.get('tw',.85)*sst(.25,.9,np.hypot(x-f.X1,(y-ye)*.8)/Lc)*sst(f.X1-30,f.X1+25,x)) if q.get('tips') else w
                add(s.W3(X,y,x),uv,F,w)
            elif q['kind']=='disc':                                                       # 左右の腹びれがつながった吸盤
                cx=float(f.X(q['center'])); X=y; rx=np.where(x<cx,cx-x.min(),x.max()-cx); r=np.clip(np.hypot((x-cx)/rx,X/np.abs(X).max()),0,1.05); yb=float(np.interp(cx,f.PX,f.PB)); Y=yb-7+q['depth']*f.k*r**1.25+(x-cx)*q.get('tilt',.10); w=s.spw(np.full(len(x),cx)); wl=sst(-26,26,X); e=.85*sst(.12,.8,r); ew=w*(1-e)[:,None]; ew[:,s.ID['PelvicFin_L']]+=e*wl; ew[:,s.ID['PelvicFin_R']]+=e*(1-wl); add(s.W3(X,Y,x),uv,F,ew)
            else:
                bx,by,lat=s.pel; dx=x-bx; dy=y-by; th=np.radians(q.get('splay',30)); X=lat+dy*np.sin(th)+dx*.05+1.3*np.sin(dx/30); d=np.hypot(np.maximum(dx,0),np.maximum(dy,0)); w0=s.spw(np.full(len(x),bx+3)); sfy=s.surf(bx,by-1)[1]
                yb=np.interp(lat,s.Xs[np.argmin(abs(s.xs-bx))][:len(s.Xs[0])//2],s.Ys[np.argmin(abs(s.xs-bx))][:len(s.Xs[0])//2]); up=by-yb
                for sd,m in((1,'L'),(-1,'R')): add(s.W3(X*sd,by-up-2.+dy*np.cos(th),x),uv,F,s.mix(w0,'PelvicFin_'+m,sst(4,34,d)),sd<0)
        pc=c['pect']; P,uv,F=s.grid('pectoral',7); ins=pc.get('inset',0)*f.k
        if pc['mode']=='fan': a,b=P[:,0]-6,P[:,1]
        else:
            bx,by=f.PL([pc['base']])[0]; ax=np.radians(pc['axis']); dx,dy=P[:,0]-bx,P[:,1]-by; a=dx*np.cos(ax)+dy*np.sin(ax)-ins; b=(-dx*np.sin(ax)+dy*np.cos(ax))*(-1 if pc.get('flip') else 1)
        Ad=np.array(pc['Ad'],float); Ad/=np.linalg.norm(Ad); Bd=np.array(pc.get('Bd',(.30,-.93,.02)),float); Bd-=Ad*(Bd@Ad); Bd/=np.linalg.norm(Bd); Cd=np.cross(Ad,Bd); L=pc['len']*f.k; am=np.maximum(a,0); s.Ad,s.Bd=Ad,Bd
        for sd,m in((1,'L'),(-1,'R')):
            q=np.outer(a,Ad)+np.outer(b,Bd)+np.outer(-.10*L*(am/L)**2+1.2*np.sin(b/7)*np.clip(am/L,0,1),Cd*(np.sign(Cd[0]) or 1)); PP=np.stack([(s.pec[2]+q[:,0])*K*sd,(OY-s.pec[1]+q[:,1])*K,(s.OX-s.pec[0]+q[:,2])*K],-1); w=np.zeros((len(a),len(s.bn))); t=sst(-8,8,a); t2=sst(L*.2,L*.62,a)
            w[:,s.ID['Head']]=1-t; w[:,s.ID['PectoralFin_'+m]]=t*(1-t2); w[:,s.ID['PectoralFin2_'+m]]=t*t2; add(PP,uv,F,w,sd<0)
        s.finsP=out
        # ひげ・棘(体の素材を使う細い管)
        def tube(p,r,uvp,wt):
            p=np.asarray(p,float); n=17 if not s.lite else 9; m=12 if not s.lite else 8; u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; from scipy.interpolate import PchipInterpolator as Pc; C=Pc(u,p)(np.linspace(0,u[-1],n)); T=np.gradient(C,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); A=np.cross(T,[0.,0.3,1.]); A/=np.linalg.norm(A,axis=1,keepdims=True); Bn=np.cross(T,A); th=np.linspace(0,2*np.pi,m,endpoint=False); rr=np.linspace(r[0],r[1],n)*K
            V=C[:,None]+rr[:,None,None]*(np.cos(th)[None,:,None]*A[:,None]+np.sin(th)[None,:,None]*Bn[:,None]); N=(V-C[:,None]).reshape(-1,3); N/=np.linalg.norm(N,axis=1,keepdims=True); F=[]
            for i in range(n-1):
                for j in range(m): a,b=i*m+j,i*m+(j+1)%m; F+=[(a,b,b+m),(a,b+m,a+m)]
            F=np.array(F); V=V.reshape(-1,3); o=(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])*N[F[:,0]]).sum(1); F=F[:,::-1] if np.median(o)<0 else F; return [V,N,np.tile(uvp,(len(V),1)),F,wt(np.repeat(np.linspace(0,1,n),m),V)]
        def uvat(q): x,y=f.PL([q])[0]; i=np.argmin(abs(f.SX-x)); return [(x-f.X0)/(f.X1-f.X0),1-np.interp(-y,-f.RT[i][1],f.RT[i][0])]
        ex=[]
        for q in c.get('tubes',[]):
            for sd,n in((1,'L'),(-1,'R')): ex.append(tube([s.W3(z*f.k*sd,f.Y(y),f.X(x)) for x,y,z in q['pts']],np.array(q['r'])*f.k,uvat(q['uv']),lambda t,V,n=n:s.mix(np.tile(s.one('Jaw'),(len(t),1)),'Barbel_'+n,sst(.05,.45,t))))
        for q in c.get('spines',[]):
            a,b=f.PL([q['a']])[0],f.PL([q['b']])[0]; ex.append(tube([s.W3(0,a[1],a[0]),s.W3(0,(a[1]+b[1])/2,(a[0]+b[0])/2),s.W3(0,b[1],b[0])],np.array(q['r'])*f.k,uvat(q['uv']),lambda t,V,a=a,q=q:s.mix(s.spw(np.full(len(t),a[0])),q['bone'],sst(0,.6,t)*q.get('fw',.8))))
        if c.get('ovi'):
            q=c['ovi']; x0=float(f.X(q['pts'][0][0])); P=np.array([s.W3(0,f.Y(y),f.X(x)) for x,y in q['pts']]); from scipy.interpolate import PchipInterpolator as Pc
            u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; R=np.array(q['r'])*f.k*K; e=R[1]*.95; g=np.r_[np.linspace(0,u[-1]-e,24),u[-1]-e+e*np.sin(np.linspace(0,np.pi/2,8)[1:])]; C=Pc(u,P)(g); T=Pc(u,P)(g+1e-4)-Pc(u,P)(g-1e-4); T/=np.linalg.norm(T,axis=1,keepdims=True); A=np.tile([1.,0,0],(len(g),1)); Bn=np.cross(T,A); m=16; th=np.linspace(0,2*np.pi,m,endpoint=False)
            rr=np.interp(g,[0,u[-1]*.25,u[-1]],[R[0],(R[0]+R[1])/2,R[1]]); q1=np.clip((g-(u[-1]-e))/e,0,1); rr=rr*np.sqrt(np.maximum(1-q1**2,1e-4)); N0=np.cos(th)[None,:,None]*A[:,None]+np.sin(th)[None,:,None]*Bn[:,None]; V=(C[:,None]+rr[:,None,None]*N0).reshape(-1,3); N=(N0*np.sqrt(np.maximum(1-q1**2,0))[:,None,None]+T[:,None]*q1[:,None,None]).reshape(-1,3); N/=np.linalg.norm(N,axis=1,keepdims=True); n=len(g)
            F=np.array([t for i in range(n-1) for j in range(m) for k in[(j+1)%m] for t in((i*m+j,i*m+k,i*m+k+m),(i*m+j,i*m+k+m,i*m+j+m))]); o=(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])*N[F[:,0]]).sum(1); F=F[:,::-1] if np.median(o)<0 else F; t=np.repeat(g/u[-1],m)
            uv0,uv1=np.array(uvat(q['uv'])),np.array(uvat(q['uv2'])); w=s.mix(s.mix(s.mix(s.spw(np.full(len(t),x0)),'Ovipositor1',sst(.0,.12,t)),'Ovipositor2',sst(.15,.45,t)),'Ovipositor3',sst(.45,.75,t)); h=1.; ex.append([V,N,np.tile(uv1,(len(V),1)),F,w]); s.ovi_mid=C[8]
        if ex: s.B=cat([s.B]+ex)
    def tipw(s,w,q,x,e):
        """ひれ先の骨へ重みを分ける。x=並びの座標, e=先端ほど1"""
        n=q['n'].capitalize(); P=s.f.PL(q['tips']); c=P[:,1] if q['kind']=='caudal' else P[:,0]; a=np.zeros((len(x),len(c)))
        if len(c)==1: a[:,0]=1
        else:
            for i in range(len(c)): a[:,i]=np.interp(x,c,np.eye(len(c))[i])
        w=w*(1-e)[:,None]
        for i in range(len(c)): w[:,s.ID[f'{n}Tip{i+1}']]+=a[:,i]*e
        return w
    def gills(s):
        """えらぶた: 体の表面をなぞった薄い板(外側=体と同じ模様、内側=暗い膜)。閉じると体に重なる"""
        f=s.f; g=f.c.get('gill')
        if not g: return
        H=f.PL(g['hinge']); O=f.PL(f.c['oper']); H=H[np.argsort(H[:,1])]; O=O[np.argsort(O[:,1])]; nu,nv=22,26; V=np.linspace(0,1,nv); y0,y1=O[0,1]+2,O[-1,1]-1
        yy=y0+(y1-y0)*V; ex=np.interp(yy,O[:,1],O[:,0]); hx=np.minimum(np.interp(yy,H[:,1],H[:,0]),ex-6); u=np.linspace(0,1,nu); X=hx[None]+(ex-hx)[None]*u[:,None]; Y=np.repeat(yy[None],nu,0); S=np.array([[s.surf(X[i,j],Y[i,j]) for j in range(nv)] for i in range(nu)]); UV=np.array([[(f.uofx(X[i,j]),1-np.interp(-Y[i,j],-f.rt(X[i,j])[1],f.rt(X[i,j])[0])) for j in range(nv)] for i in range(nu)])
        D=np.array([1-3.5/2048,.5]); ex=hx+(ex-hx)*(1-np.abs(2*np.clip(V*.94+.03,0,1)-1)**3.2)**.5; X=hx[None]+(ex-hx)[None]*u[:,None]; S=np.array([[s.surf(X[i,j],Y[i,j]) for j in range(nv)] for i in range(nu)]); UV=np.array([[(f.uofx(X[i,j]),1-np.interp(-Y[i,j],-f.rt(X[i,j])[1],f.rt(X[i,j])[0])) for j in range(nv)] for i in range(nu)]); ed=np.minimum(sst(0,.35,u)[:,None],sst(0,.16,V)[None]*sst(0,.12,1-V)[None]); F=[]
        for i in range(nu-1):
            for j in range(nv-1): a=i*nv+j; F+=[(a,a+1,a+nv+1),(a,a+nv+1,a+nv)]
        F=np.array(F); out=[s.B]; e=g.get('lift',1.5)
        def patch(sd,off,uv,bone,inside,wt,g2=0.):
            P=s.W3((S[...,0]+off)*sd,S[...,1],X+g2); P=P.reshape(-1,3); n=nrm(P,F); n=-n if n[:,0].mean()*sd<0 else n; FF=F[:,::-1] if (np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])*n[F[:,0]]).sum()<0 else F
            if inside: n=-n; FF=FF[:,::-1]
            w=np.tile(s.one('Head'),(len(P),1)); w=s.mix(w,bone,np.broadcast_to(wt,(nu,nv)).ravel().astype(float)); out.append([P,n,uv.reshape(-1,2),FF,w])
        dk=np.stack([1-4.5/2048+1.5/2048*np.broadcast_to(u[:,None],(nu,nv)),.3+.4*np.broadcast_to(V[None],(nu,nv))],-1); wt=sst(0,.18,u)[:,None]*np.ones(nv)[None]
        for sd,n in((1,'L'),(-1,'R')):
            patch(sd,-.6+(e+.6)*ed,UV,'Operculum_'+n,False,wt); patch(sd,-1.3+(e+.7)*ed,dk,'Operculum_'+n,True,wt)
            patch(sd,-1.6+(e+.8)*ed,dk,'GillMembrane_'+n,False,wt); patch(sd,-1.8+(e+.8)*ed,dk,'GillMembrane_'+n,True,wt); patch(sd,-1.9+(e+.5)*ed,dk,'Head',False,wt*0)
        s.B=cat(out)
    # ---------- GLB ----------
    def export(s,out,clips=()):
        f=s.f; c=f.c; buf=bytearray(); views=[]; acc=[]; CT={np.float32:5126,np.uint16:5123,np.uint32:5125,np.uint8:5121}
        def view(b,t=None):
            while len(buf)%4: buf.append(0)
            v={'buffer':0,'byteOffset':len(buf),'byteLength':len(b)}; v.update({'target':t} if t else {}); buf.extend(b); views.append(v); return len(views)-1
        def ac(a,typ,t=None,mm=False):
            a=np.ascontiguousarray(a); d={'bufferView':view(a.tobytes(),t),'componentType':CT[a.dtype.type],'count':len(a),'type':typ}
            if mm: d['min']=np.atleast_1d(a.min(0)).tolist(); d['max']=np.atleast_1d(a.max(0)).tolist()
            acc.append(d); return len(acc)-1
        names=['body_color.jpg','body_normal.jpg','body_orm.jpg','body_emissive.jpg','body_irid.jpg','eye.jpg','fins.png','fins_normal.jpg']; images=[]
        for n in names:
            b=open(f.wd+n,'rb').read()
            if s.lite: a=cv2.imread(f.wd+n,-1); a=cv2.resize(a,None,fx=.5,fy=.5,interpolation=3); b=cv2.imencode('.'+n[-3:],a,[1,88] if n.endswith('jpg') else [])[1].tobytes()
            images.append({'name':n[:-4],'mimeType':'image/png' if n.endswith('png') else 'image/jpeg','bufferView':view(b)})
        tx=lambda i,**k:{'index':i,**k}; nm=c['key'].capitalize(); cc=c.get('cc',.5)
        mats=[{'name':nm+'_Body','pbrMetallicRoughness':{'baseColorTexture':tx(0),'metallicRoughnessTexture':tx(2),'metallicFactor':1,'roughnessFactor':1},'normalTexture':tx(1,scale=1.),'occlusionTexture':tx(2),'emissiveTexture':tx(3),'emissiveFactor':[1,1,1],'extensions':{'KHR_materials_clearcoat':{'clearcoatFactor':cc,'clearcoatRoughnessFactor':.18},'KHR_materials_iridescence':{'iridescenceFactor':.7,'iridescenceTexture':tx(4),'iridescenceIor':1.42,'iridescenceThicknessMinimum':180,'iridescenceThicknessMaximum':330}}},
         {'name':nm+'_Eye','pbrMetallicRoughness':{'baseColorTexture':tx(5),'metallicFactor':.1,'roughnessFactor':.3},'extensions':{'KHR_materials_specular':{'specularFactor':.25},'KHR_materials_clearcoat':{'clearcoatFactor':1,'clearcoatRoughnessFactor':.03}}},
         {'name':nm+'_Fins','pbrMetallicRoughness':{'baseColorTexture':tx(6),'metallicFactor':0,'roughnessFactor':.46},'normalTexture':tx(7,scale=.8),'alphaMode':'BLEND','doubleSided':True}]
        if s.lite: mats[0]['extensions'].pop('KHR_materials_iridescence')
        nodes=[]; meshes=[]; nb=len(s.bn)
        for i,b in enumerate(s.bn):
            p=s.ID[b[1]] if b[1] else None; t=s.bp[i]-(s.bp[p] if p is not None else 0); nodes.append({'name':b[0],'translation':[float(v) for v in t]})
            if p is not None: nodes[p].setdefault('children',[]).append(i)
        s.tris=0; mr=[]
        for mi,(n,(p,nn,t,F,w)) in enumerate({'Body':s.B,'Eyes':cat(s.eyesP),'Fins':cat(s.finsP)}.items()):
            ix=np.argsort(-w,1)[:,:4]; ww=np.take_along_axis(w,ix,1); ww/=ww.sum(1,keepdims=True); nn=nn/np.maximum(np.linalg.norm(nn,axis=1,keepdims=True),1e-9); ix=np.where(ww>0,ix,0); s.tris+=len(F); at={'POSITION':ac(p.astype(np.float32),'VEC3',34962,True),'NORMAL':ac(nn.astype(np.float32),'VEC3',34962),'TEXCOORD_0':ac(t.astype(np.float32),'VEC2',34962),'JOINTS_0':ac(ix.astype(np.uint8),'VEC4',34962),'WEIGHTS_0':ac(ww.astype(np.float32),'VEC4',34962)}
            meshes.append({'name':n,'primitives':[{'attributes':at,'indices':ac(F.astype(np.uint16 if len(p)<65535 else np.uint32).ravel(),'SCALAR',34963),'material':mi}]}); nodes.append({'name':n,'mesh':mi,'skin':0}); mr.append(len(nodes)-1)
        ibm=np.tile(np.eye(4),(nb,1,1)); ibm[:,:3,3]=-s.bp; skin={'name':nm+'Rig','joints':list(range(nb)),'skeleton':0,'inverseBindMatrices':ac(ibm.transpose(0,2,1).reshape(nb,16).astype(np.float32),'MAT4')}
        nodes.append({'name':nm,'children':[0]+mr,'extras':{'species':c['sci'],'name_ja':c['ja'],'length_cm':c['adult_cm']}}); anims=[]
        for n,D,t,r,tr,ex,sc in clips:
            ti=ac(t.astype(np.float32),'SCALAR',mm=True); sm=[];ch=[]
            for bn,e in r.items():
                if bn not in s.ID: continue
                e=[np.broadcast_to(np.asarray(v,float),t.shape) for v in e]
                if max(np.abs(v).max() for v in e)<1e-6: continue
                qq=quat(*e); g=np.sign(np.sum(qq[1:]*qq[:-1],1)); g[g==0]=1; qq[1:]*=np.cumprod(g)[:,None]; sm.append({'input':ti,'output':ac(qq.astype(np.float32),'VEC4'),'interpolation':'LINEAR'}); ch.append({'sampler':len(sm)-1,'target':{'node':s.ID[bn],'path':'rotation'}})
            for bn,e in sc.items():
                e=np.stack([np.broadcast_to(np.asarray(v,float),t.shape) for v in e],-1)
                if np.abs(e-1).max()<1e-4: continue
                sm.append({'input':ti,'output':ac(e.astype(np.float32),'VEC3'),'interpolation':'LINEAR'}); ch.append({'sampler':len(sm)-1,'target':{'node':s.ID[bn],'path':'scale'}})
            sm.append({'input':ti,'output':ac((tr+s.bp[0]).astype(np.float32),'VEC3'),'interpolation':'LINEAR'}); ch.append({'sampler':len(sm)-1,'target':{'node':0,'path':'translation'}}); anims.append({'name':n,'samplers':sm,'channels':ch,'extras':ex})
        J={'asset':{'version':'2.0','generator':'fish-model-builder'},'extensionsUsed':['KHR_materials_specular','KHR_materials_clearcoat']+([] if s.lite else ['KHR_materials_iridescence']),'scene':0,'scenes':[{'name':nm,'nodes':[len(nodes)-1]}],'nodes':nodes,'meshes':meshes,'skins':[skin],'materials':mats,'textures':[{'source':i,'sampler':0} for i in range(len(images))],'images':images,'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':33071,'wrapT':33071}],'accessors':acc,'bufferViews':views}
        if anims: J['animations']=anims
        while len(buf)%4: buf.append(0)
        J['buffers']=[{'byteLength':len(buf)}]; js=json.dumps(J,ensure_ascii=False,separators=(',',':')).encode(); js+=b' '*(-len(js)%4); open(out,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(buf))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(buf),0x004E4942)+buf); s.mb=(len(js)+len(buf))/1e6
def cat(L):
    o=0; z=[[],[],[],[],[]]
    for a in L:
        for i in(0,1,2,4): z[i].append(a[i])
        z[3].append(a[3]+o); o+=len(a[0])
    return [np.concatenate(q) for q in z]
def quat(ax,ay,az):                                                                  # Y→X→Z 度
    ax,ay,az=[np.radians(v)/2 for v in(ax,ay,az)]; cx,sx,cy,sy,cz,sz=np.cos(ax),np.sin(ax),np.cos(ay),np.sin(ay),np.cos(az),np.sin(az); q=np.stack([sx*cy*cz+cx*sy*sz,cx*sy*cz-sx*cy*sz,cx*cy*sz-sx*sy*cz,cx*cy*cz+sx*sy*sz],-1); return q/np.linalg.norm(q,axis=1,keepdims=True)
