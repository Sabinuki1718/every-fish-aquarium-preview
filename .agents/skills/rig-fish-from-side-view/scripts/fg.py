"""側面図1枚から、リグ付きの写実的な魚モデルを作る汎用ジェネレーター
   正規化座標: 吻端 x=80, 尾端 x=1175 (全長1095)。書き出しは 頭=+Z 上=+Y 魚の左=+X, 全長1.0"""
import cv2, numpy as np, json, struct, os
from scipy.interpolate import PchipInterpolator as Pch
from scipy import ndimage as nd
from scipy.ndimage import gaussian_filter1d as gf
sst=lambda a,c,x:np.clip((np.asarray(x,float)-a)/(c-a),0,1)**2*(3-2*np.clip((np.asarray(x,float)-a)/(c-a),0,1))
K=1/1095.; Q=2; SC=3
G=lambda a,s:cv2.GaussianBlur(a,(0,0),s)
class Fish:
    def __init__(s,c):
        s.c=c; s.key=c['key']; s.k=1095./(c['xr'][1]-c['xr'][0]); s.wd=f'work/{s.key}/'; os.makedirs(s.wd,exist_ok=True)
        s.measure(); s.shape()
    X=lambda s,x:(np.asarray(x,float)-s.c['xr'][0])*s.k+80
    Y=lambda s,y:(np.asarray(y,float)-s.c['ym'])*s.k+430
    def PL(s,pts): return np.array([(s.X(a),s.Y(b)) for a,b in pts])
    def fx(s,pts,scale=1.): p=np.array(pts,float); return Pch(s.X(p[:,0]),p[:,1]*scale)
    # ---------------------------------------------------------------- 画像と輪郭
    def measure(s):
        c=s.c; im=cv2.imread('src/'+c['img']); h,w=im.shape[:2]; s.yo=float(np.floor(max(s.Y(0),c.get('ymin',40)))); s.H=int((min(s.Y(h),c.get('ymax',900))-s.yo)*Q); s.W=1262*Q
        A=np.array([[s.k*Q,0,(80-c['xr'][0]*s.k)*Q],[0,s.k*Q,(430-c['ym']*s.k-s.yo)*Q]])
        s.im=cv2.warpAffine(im,A,(s.W,s.H),flags=cv2.INTER_LANCZOS4,borderMode=cv2.BORDER_CONSTANT,borderValue=(255,255,255))
        yy,xx=np.mgrid[0:s.H,0:s.W].astype(np.float32); s.xx=(xx+.5)/Q; s.yy=(yy+.5)/Q+s.yo
        m=(G(s.im.min(axis=2),1.6)<c.get('thr',249)).astype(np.uint8); n,lab,st,_=cv2.connectedComponentsWithStats(m); m=(lab==1+np.argmax(st[1:,4])).astype(np.uint8)
        ff=np.pad(m,1); cv2.floodFill(ff,np.zeros((s.H+4,s.W+4),np.uint8),(0,0),1); m=m|(1-ff[1:-1,1:-1]); s.mask=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))>0
        s.X0=float(s.X(c['body'][0])); s.X1=float(s.X(c['body'][1])); X=np.linspace(s.X0,s.X1,1900)
        cols=np.arange(80,int(s.X1)); ci=(cols*Q).astype(int); top=np.argmax(s.mask[:,ci],0)/Q+s.yo; bot=(s.H-1-np.argmax(s.mask[::-1,ci],0))/Q+s.yo
        def prof(arr,skip,man,fr):
            sk=[(s.X(a),s.X(b)) for a,b in skip]; M=s.PL(man); lo=s.X(fr)
            pts=[(x,arr[x-80]) for x in range(int(lo),int(s.X1)-6,13) if not any(a<=x<=b for a,b in sk) and np.abs(M[:,0]-x).min()>5]
            p=np.array(sorted(pts+[tuple(m) for m in M])); _,i=np.unique(p[:,0],return_index=True); y=Pch(p[i,0],p[i,1])(X); g=gf(y,14*1900/(s.X1-s.X0)/2)
            w=np.clip((X-lo-6)/40,0,1)*np.clip((s.X1-32-X)/25,0,1); return y*(1-w)+g*w
        s.PX=X; s.PT=prof(top,c['tskip'],c['top'],c['front']); s.PB=prof(bot,c['bskip'],c['bot'],c['front'])
        v=s.im.copy()
        for y,col in((s.PT,(0,0,255)),(s.PB,(255,0,255))): cv2.polylines(v,[np.stack([X*Q,(y-s.yo)*Q],1).astype(np.int32)],False,col,1,cv2.LINE_AA)
        cv2.circle(v,(int(s.X(c['eye'][0])*Q),int((s.Y(c['eye'][1])-s.yo)*Q)),int(c['eye'][2]*s.k*Q),(0,255,0),1); ml=s.PL(c['mouth']['line']); cv2.polylines(v,[np.stack([ml[:,0]*Q,(ml[:,1]-s.yo)*Q],1).astype(np.int32)],False,(0,255,255),1)
        op=s.PL(c['oper']); cv2.polylines(v,[np.stack([op[:,0]*Q,(op[:,1]-s.yo)*Q],1).astype(np.int32)],False,(255,255,0),1); cv2.imwrite(s.wd+'outline.jpg',cv2.resize(v,None,fx=.55,fy=.55,interpolation=3))
    # ---------------------------------------------------------------- 断面
    def shape(s):
        c=s.c; h0=s.fx(c['hw'],s.k); a0=s.X1-(s.X1-s.X0)*.085; s.hw=lambda x:np.where(np.asarray(x)>a0,h0(min(a0,1e9))*np.clip((s.X1+.8-np.asarray(x,float))/(s.X1+.8-a0),0,1)**.92,h0(np.minimum(x,a0))); s.hw=(lambda x:np.maximum(h0(x),.5)) if c.get('blunt') else s.hw; s.yc=s.fx(c['yc']); s.nT=s.fx(c['nT']); s.nB=s.fx(c['nB'])
        s.EX,s.EY=float(s.X(c['eye'][0])),float(s.Y(c['eye'][1])); s.ER=c['eye'][2]*s.k; m=c['mouth']; ml=s.PL(m['line']); s.my=lambda x:np.interp(x,ml[:,0],ml[:,1])
        sg=np.array(m['sig'],float); s.ms=lambda x:np.interp(x,s.X(sg[:,0]),sg[:,1]*s.k); s.mA=float(s.X(m['apex'])); s.mC=float(s.X(m['corner'])); u_=m.get('under'); s.mu=(lambda x:np.ones(np.shape(x))) if u_ is None else (lambda x:sst(float(s.X(u_))-1.,float(s.X(u_))+1.5,x)); s.mt=1. if u_ is None else 0.   # under=下あごの先の x。口が吻の下にある魚で、吻の先を口の中にしない
        op=s.PL(c['oper']); op=op[np.argsort(op[:,1])]; s.op=lambda y:np.interp(y,op[:,1],op[:,0]); s.opr=(op[0,1],op[-1,1])
        s.SX=np.linspace(s.X0+.01,s.X1-.01,1200); r=[s.ringmap(x) for x in s.SX]; s.ARC=np.array([a[3] for a in r]); s.YC=np.array([a[4] for a in r]); s.RT=[(a[1],a[2]) for a in r]
        s.arcI=lambda x,y:np.interp(-y,-s.rt(x)[1],s.rt(x)[0])*np.interp(x,s.SX,s.ARC); s.eyearc=bool(c.get('eyearc')); s.eref=s.EY+.4*s.ER
        if s.eyearc: s.ec=s.arcI(s.EX,s.EY+s.ER)+s.ER-s.arcI(s.EX,s.eref)
    def rt(s,x):
        i=np.clip(np.interp(x,s.SX,np.arange(1200)),0,1198.999); j=int(i); w=i-j; V=np.linspace(0,1,401); return V,np.interp(V,*s.RT[j])*(1-w)+np.interp(V,*s.RT[j+1])*w
    def eye_r(s,x,V,y):
        """目の中心からの距離(目の半径=1)。x,V,y は同じ形。x は列ごとに一定"""
        if not s.eyearc: return np.hypot(x-s.EX,y-s.EY)/s.ER
        ux=np.linspace(s.EX-2*s.ER,s.EX+2*s.ER,60); a0=np.interp(x,ux,[s.arcI(u,s.eref) for u in ux]); return np.hypot(x-s.EX,V*np.interp(x,s.SX,s.ARC)-a0-s.ec)/s.ER
    def ring(s,x,phi):
        t,b=np.interp(x,s.PX,s.PT),np.interp(x,s.PX,s.PB); c=t+(b-t)*s.yc(x); w=s.hw(x); C=np.maximum(np.cos(phi),0); S=np.sin(phi); n=np.where(S>=0,s.nT(x),s.nB(x))
        return w*C**(2/n),np.where(S>=0,c-(c-t)*np.abs(S)**(2/n),c+(b-c)*np.abs(S)**(2/n)),c
    def ringmap(s,x,F=801,cmin=.55):
        ph=np.linspace(-np.pi/2,np.pi/2,F); X,y,c=s.ring(x,ph); da=np.hypot(np.diff(X),np.diff(y)); a=np.r_[0,np.cumsum(da)]
        sl=np.maximum(np.abs(np.diff(y))/np.maximum(da,1e-9),cmin)*da; q=np.r_[0,np.cumsum(sl)]; m=np.argmin(np.abs(ph)); yb,yt=y[0],y[-1]
        return ph,a/a[-1],np.r_[yb+(c-yb)*q[:m+1]/q[m],(c+(yt-c)*(q[m:]-q[m])/(q[-1]-q[m]))[1:]],a[-1],c
    # ---------------------------------------------------------------- テクスチャ
    def J(s,f,a,q=92):
        k=getattr(s,'mm',None)                                                          # 口の中は凹凸とつやを消す（試作で追加）
        if k is not None and f.startswith('body_') and f[5:] in('normal.jpg','orm.jpg','irid.jpg'):
            z=cv2.resize(k,(a.shape[1],a.shape[0]),interpolation=1); z=z[...,None] if a.ndim==3 else z; t={'n':(255,128,128),'o':(0,250,150),'i':(0,0,0)}[f[5]]; a=(a*(1-z)+(np.array(t,float) if a.ndim==3 else 0)*z).clip(0,255).astype(np.uint8)
        v={'body_normal.jpg':(255,128,128),'body_orm.jpg':(0,185,255),'body_emissive.jpg':0,'body_irid.jpg':0}.get(f)
        if s.c.get('gill') and v is not None: a=a.copy(); a[:,-8:]=v
        cv2.imwrite(s.wd+f,a,[1,q] if f.endswith('jpg') else [])
    def textures(s):
        c=s.c; xx,yy=s.xx,s.yy; H,W=s.H,s.W; rng=np.random.default_rng(3); S=sst; cv=lambda x,y:(int(round(x*Q)),int(round((y-s.yo)*Q)))
        col1=np.arange(W)/Q; top=np.interp(col1,s.PX,s.PT,left=1e4,right=1e4)[None]; bot=np.interp(col1,s.PX,s.PB,left=-1e4,right=-1e4)[None]; s.top,s.bot=top,bot
        IT=c.get('inset',(7,4))[0]*np.clip((xx-s.X0-20)/60,.3,1)*np.clip((s.X1-6-xx)/40,.4,1); IB=c.get('inset',(7,4))[1]
        gd=np.abs(yy-s.my(xx)); gapm=np.exp(-(gd/np.maximum(s.ms(xx),.5))**4)*np.clip((s.mA+3-xx)/6,0,1)
        br=G(s.im.min(axis=2),1.5); fr=xx<s.mA+14
        valid=(yy>top+IT)&(yy<bot-IB)&(xx>s.X0+1.5)&(xx<s.X1-2)&~(fr&(br>c.get('lipthr',200)))&(gapm<.35)
        if c.get('usemask'): valid&=cv2.erode(s.mask.astype(np.uint8),np.ones((3,3),np.uint8),iterations=c['usemask'])>0
        src=s.im.copy()
        for cl in c.get('clone',[]):                                            # 体に重なった胸びれを、近くの体側で埋める
            p=s.PL(cl['poly']); d=np.array(cl['d'])*s.k; mk=np.zeros((H,W),np.uint8); cv2.fillPoly(mk,[np.array([cv(*q) for q in p],np.int32)],255); mk=cv2.dilate(mk,np.ones((9,9),np.uint8))
            M=np.float32([[1,0,-d[0]*Q],[0,1,-d[1]*Q]]); sh=cv2.warpAffine(src,M,(W,H),borderMode=cv2.BORDER_REFLECT)
            ys,xs=np.where(mk); a,b,e,f=xs.min()-4,xs.max()+5,ys.min()-4,ys.max()+5; out=cv2.seamlessClone(sh[e:f,a:b],src,mk[e:f,a:b],((a+b)//2,(e+f)//2),cv2.NORMAL_CLONE); src=out
        s.clean=src
        if c.get('usemask'): idx=nd.distance_transform_edt(~valid,return_distances=False,return_indices=True); src=np.where(valid[...,None]|(gapm>.35)[...,None],src,G(src[idx[0],idx[1]],3.)).astype(np.uint8)
        er=np.hypot(xx-s.EX,yy-s.EY)/s.ER; k=np.clip((.93-er)/.05,0,1)[...,None]; src=src if s.eyearc else (src*(1-k)+np.array(c.get('socket',(50,54,54)))*k).astype(np.uint8)
        # 目の真上(両目の間)は、目の前後の頭の色で埋める
        ew=1.22 if 'eyefill' not in c else c['eyefill']+.08; e0,e1=s.EX-s.ER*ew,s.EX+s.ER*ew; dt=yy-top; zone=(xx>e0)&(xx<e1)&((yy<s.EY-s.ER*.90)|((dt<IT*2.4)&(yy<s.EY)&(er>.93))|(s.eyearc&(er<c.get('eyefill',1.13))))&(dt>-30)
        sx0,sx1=e0-(xx-e0)*.35,e1+(e1-xx)*.35; t0,t1=np.interp(sx0,s.PX,s.PT),np.interp(sx1,s.PX,s.PT); q=np.clip((xx-e0)/(e1-e0),0,1).astype(np.float32); dd=np.clip(dt,IT+1,None)
        L_=cv2.remap(src,(sx0*Q).astype(np.float32),((t0+dd-s.yo)*Q).astype(np.float32),1); R_=cv2.remap(src,(sx1*Q).astype(np.float32),((t1+dd-s.yo)*Q).astype(np.float32),1)
        zf=G(zone.astype(np.float32),2.)*(zone|(er>1.0)|s.eyearc); mixc=L_*(1-q[...,None])+R_*q[...,None]; src=np.where((zf>.02)[...,None],src*(1-zf[...,None])+mixc*zf[...,None],src).clip(0,255).astype(np.uint8); valid|=zone&(yy>top+IT)
        idx=nd.distance_transform_edt(~valid,return_distances=False,return_indices=True); fill=src[idx[0],idx[1]]
        my=np.where(yy<top+IT,2*(top+IT)-yy,np.where(yy>bot-IB,2*(bot-IB)-yy,yy)); ok=(np.abs(my-yy)<34)&(xx>s.X0+26)&(xx<s.X1-10); my=np.where(ok,my,yy).astype(np.float32)
        refl=cv2.remap(src,(xx*Q-.5),(my-s.yo)*Q-.5,cv2.INTER_LINEAR); soft=G(fill,4.); use=ok&~valid&(my!=yy)&(gapm<.35)&((cv2.remap(valid.astype(np.float32),(xx*Q-.5),(my-s.yo)*Q-.5,1)>.98)|(not c.get('usemask')))
        src=np.where(valid[...,None],src,np.where(use[...,None],refl,soft)); gm=(gapm*.95)[...,None]
        src=(src*(1-gm)+np.array(c['mouth'].get('inner',(30,26,44)))*gm).clip(0,255).astype(np.uint8)
        # --- UVへ焼き込み
        TW,TH=2048,1024; u=(np.arange(TW)+.5)/TW; v=(np.arange(TH)+.5)/TH; T=np.stack([np.interp(v,a,b) for a,b in s.RT]); xs=s.xofu(u); fi=np.interp(xs,s.SX,np.arange(1200)); i0=np.minimum(fi.astype(int),1198); fr_=(fi-i0)[:,None]
        Yi=(T[i0]*(1-fr_)+T[i0+1]*fr_).T[::-1].astype(np.float32); Xi=np.broadcast_to(xs.astype(np.float32),(TH,TW)).copy(); Xm=Xi
        if c.get('snout'):
            q=np.linspace(s.X0,s.X0+c['snout'],400); w=s.hw(q); ds=np.hypot(np.gradient(q),np.gradient(w)); a=np.cumsum(np.maximum(np.gradient(q),.62*ds)); a=(a-a[0])/(a[-1]-a[0])*c['snout']+s.X0; Xm=np.interp(Xi,q,a).astype(np.float32); Xm=np.where(Xi<q[-1],Xm,Xi).astype(np.float32); tm=np.interp(Xi,s.PX,s.PT); bm=np.interp(Xi,s.PX,s.PB); Yi_=np.interp(Xm,s.PX,s.PT)+(Yi-tm)/(bm-tm)*(np.interp(Xm,s.PX,s.PB)-np.interp(Xm,s.PX,s.PT)); Yo,Yi=Yi,Yi_.astype(np.float32)
        mapx,mapy=(Xm*Q-.5).astype(np.float32),((Yi-s.yo)*Q-.5).astype(np.float32)
        col=cv2.remap(src,mapx,mapy,cv2.INTER_LANCZOS4,borderMode=cv2.BORDER_REPLICATE); Yi=Yo if c.get('snout') else Yi
        s.mm=(np.clip(1.6*np.exp(-(np.abs(Yi-s.my(Xi))/np.maximum(s.ms(Xi),.5))**4),0,1)*np.clip((s.mA+4-Xi)/5,0,1)*s.mu(Xi)).astype(np.float32)
        z_=np.clip(s.mm*1.15,0,1)[...,None]; col=(col*(1-z_)+np.array(c['mouth'].get('inner',(30,26,44)),float)*1.15*z_).clip(0,255).astype(np.uint8)
        gw=None
        if c.get('wen',{}).get('graft'):
            VV=np.broadcast_to(v[::-1,None],(TH,TW)); gw,gsx,gsy=s.graft(Xi,VV); gsx,gsy=gsx.astype(np.float32),gsy.astype(np.float32); b0=[int(z*Q) for z in(*s.PL([c['wen']['graft']['box'][:2]])[0],*s.PL([c['wen']['graft']['box'][2:]])[0])]; pt=src.astype(np.float32); lo=G(pt,34); md=np.median(pt[b0[1]-int(s.yo*Q):b0[3]-int(s.yo*Q),b0[0]:b0[2]].reshape(-1,3),0); fl=np.clip(pt-lo+md*np.array([.95,1.,1.03]),0,255); t=cv2.remap(fl,gsx,gsy,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE); gwf=G(gw.astype(np.float32),3)[...,None]; col=(col*(1-gwf)+t*gwf).clip(0,255).astype(np.uint8)
        ph=c.get('photo') and hasattr(s,'G')
        if ph:
            VV=np.broadcast_to(v[::-1,None],(TH,TW)); co=col.astype(np.float32)
            for n,w,a,b in s.photo(Xi,VV): w=G(w.astype(np.float32),2.5)[...,None]; t=cv2.remap(s.photo_src()[n][0],a.astype(np.float32),b.astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32); co=co*(1-w)+t*w
            col=co.clip(0,255).astype(np.uint8)
        col=s.views(col,xs,v,Yi) if c.get('views') else col; sh=c.get('sharp',.45); col=cv2.addWeighted(col,1+sh,G(col,2.0),-sh,0)
        g=G(rng.normal(0,1,(TH,TW)).astype(np.float32),.9); g/=g.std(); col=np.clip(col*(1+.024*g[...,None]),0,255).astype(np.uint8)
        hsv=cv2.cvtColor(G(col,3),cv2.COLOR_BGR2HSV).astype(np.float32); h,sa,b=hsv[...,0],hsv[...,1]/255,hsv[...,2]/255; arcs=np.interp(xs,s.SX,s.ARC).astype(np.float32)
        gray=cv2.cvtColor(col,cv2.COLOR_BGR2GRAY).astype(np.float32); hp=G(gray,2.2)-G(gray,11); op=s.op(Yi)
        gate=S(s.opr[0]-4,s.opr[0]+18,Yi)*(1-S(s.opr[1]-16,s.opr[1]+4,Yi)); gro=np.exp(-((Xi-op-2)/4.0)**2)*gate*c.get('opgro',1.7)
        # --- 鱗
        hs=np.zeros_like(hp); sm=hs
        if c.get('scale'):
            q=c['scale']; gx=np.arange(60,1200.); pxf=np.interp(gx,s.X([a for a,_ in q['px']]),[b*s.k for _,b in q['px']]); cx=np.interp(Xi,gx,np.r_[0,np.cumsum(1/pxf[1:])]); pr=np.interp(Xi,s.X([a for a,_ in q['row']]),[b*s.k for _,b in q['row']])
            row=(Yi-np.interp(Xi,s.SX,s.YC))/pr; k0=np.round(row); cand=[(np.floor(cx-(kk%2)*.5)+dc+(kk%2)*.5,kk) for dk in(-1,0,1) for kk in[k0+dk] for dc in(-2,-1,0,1)]
            od=np.stack([np.where(((cx-a)/1.05)**2*np.where(cx>a,1,.2)+((row-kk)/1.02)**2<1,a,1e3) for a,kk in cand]); i=np.argmin(od,0)[None]; a=np.take_along_axis(od,i,0)[0]; kk=np.take_along_axis(np.stack([k_ for _,k_ in cand]),i,0)[0]
            hs=G(np.where(a<900,np.clip((cx-a)*.62,-.4,.7)-.18*(row-kk)**2,0).astype(np.float32),max(.8,1.5*min(1,pxf.mean()/18)))
            sm=(S(q.get('off',6),q.get('off',6)+30,Xi-np.maximum(op,s.X(q['x0'])))*(1-S(s.X1-45,s.X1-18,Xi))).astype(np.float32)
        HM=hs*c.get('scale',{}).get('amp',0)*sm+hp*c.get('hp',.010)-gro
        if c.get('wen'):
            wh=cv2.remap(s.wen(),mapx,mapy,1); wh=wh if gw is None else wh*(1-gw)+cv2.remap(s.wen(),gsx,gsy,1)*gw; wh=s.photo_h(Xi,VV,wh).astype(np.float32) if ph else wh; HM=HM+wh*c['wen'].get('n',3.)
        HM=G(HM.astype(np.float32),.8)
        gx=np.gradient(HM,axis=1)/np.gradient(xs)[None]; gy=-np.gradient(HM,axis=0)/(arcs/TH)[None]
        if ph:                                                                          # 顔の正面は、実際の面の長さで傾きを測る
            ij=np.meshgrid(np.interp(xs,s.G['xs'],np.arange(len(s.G['xs']))),(1-(np.arange(TH)+.5)/TH*1.)*0+v[::-1]*(s.G['X'].shape[1]-1),indexing='xy'); a_,b_=[np.maximum(nd.map_coordinates(s.G[n],[ij[0],ij[1]],order=1),e) for n,e in(('lx',1.),('lv',60.))]; gx=gx/a_; gy=-np.gradient(HM,axis=0)/(b_/TH)
        n=np.stack([-gx,-gy,np.ones_like(gx)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); s.J('body_normal.jpg',((n*.5+.5)*255).round().astype(np.uint8)[...,::-1],93)
        if c.get('scale'): col=np.clip(col*(1-c['scale'].get('ink',.08)*np.clip(-cv2.Laplacian(hs,cv2.CV_32F,ksize=5),-1,1)*sm)[...,None],0,255).astype(np.uint8)
        # --- 稜線を締める + コントラスト
        V=(1-v)[:,None]; r=(S(.82,.975,V)*(1-S(s.X1-70,s.X1-20,Xi)))[...,None]*c.get('ridge',.4); cf=col.astype(np.float32)/255; ref=cv2.GaussianBlur(cf[60:200].mean(0)[None],(0,0),40)*c.get('rtone',.62); ref=ref if 'rcol' not in c else np.broadcast_to(np.array(c['rcol'],np.float32)/255,ref.shape); cf=cf*(1-r)+ref*(.6+.4*cf.mean(2,keepdims=True)/np.maximum(ref.mean(2,keepdims=True),.05)).clip(.6,1.25)*r
        cf=cf**c.get('gamma',1.12); m_=cf.mean(2,keepdims=True); cf=m_+(cf-m_)*c.get('sat',1.07); col=np.clip(cf*255,0,255).astype(np.uint8); col=s.gillpaint(col); s.J('body_color.jpg',col,92)
        # --- 光沢
        sp=G(rng.normal(0,1,(TH,TW)).astype(np.float32),1.6); sp/=sp.std(); mt=c['mat'](dict(h=h,s=sa,b=b,x=Xi,y=Yi,S=S,X=s.X,Y=s.Y,V=np.broadcast_to(V,h.shape))); mt={a:G(np.broadcast_to(np.asarray(z,np.float32),h.shape).astype(np.float32).copy(),2.5) for a,z in mt.items()}
        ao=1-.30*np.clip(gro,0,1.7)/1.7; ao*=1-.6*np.exp(-((Yi-s.my(Xi))/np.maximum(s.ms(Xi),2.5))**2)*(1-S(s.mA,s.mC+4,Xi)); re=s.eye_r(Xi,np.broadcast_to(V,h.shape),Yi); ao*=1-.4*np.exp(-((re-1.03)/.05)**2)
        half=lambda a:cv2.resize(a,(1024,512),interpolation=3)
        orm=np.stack([mt['metal'],mt['rough']+.045*sp*np.clip(mt['metal']*2,0,1),ao],-1); s.J('body_orm.jpg',half((np.clip(orm,0,1)*255).astype(np.uint8)),91); s.J('body_irid.jpg',half((cv2.merge([np.clip(mt['irid'],0,1)]*3)*255).astype(np.uint8)),86); s.J('body_emissive.jpg',half(np.clip(col*mt['emis'][...,None],0,255).astype(np.uint8)),86)
        # --- 目
        E=512; R=s.ER*1.04; gyy,gxx=np.mgrid[0:E,0:E].astype(np.float32); ex=(gxx/E*2-1)*R+s.EX; ey=(gyy/E*2-1)*R+s.EY; et=c.get('eyetex',(c['eye'][0],c['eye'][1],c['eye'][2],c['eye'][2])); fx_=et[2]*s.k/s.ER; fy_=et[3]*s.k/s.ER; ex0,ey0=ex,ey; ex=(s.X(et[0])+(ex-s.EX)*fx_).astype(np.float32); ey=(s.Y(et[1])+(ey-s.EY)*fy_).astype(np.float32); eye=cv2.remap(s.im,ex*Q-.5,(ey-s.yo)*Q-.5,cv2.INTER_LANCZOS4); eye=cv2.addWeighted(eye,1.35,G(eye,5),-.35,0).astype(np.float32)
        mk=cv2.erode(s.mask.astype(np.uint8),np.ones((3,3),np.uint8),iterations=4); out_=cv2.remap(mk,ex*Q-.5,(ey-s.yo)*Q-.5,0)<1; j=nd.distance_transform_edt(out_,return_distances=False,return_indices=True); eye=np.where(out_[...,None],G(eye[j[0],j[1]],3),eye)
        px,py,pr=s.X(c['pupil'][0]),s.Y(c['pupil'][1]),c['pupil'][2]*s.k; p=(1-S(pr*.94,pr*1.04,np.hypot((ex-px)/c.get('pupil_asp',1),ey-py)))[...,None]; eye=eye*(1-p)+np.array([10,7,6])*p
        ex,ey=ex0,ey0; rim=S(.93,1.0,np.hypot(ex-s.EX,ey-s.EY)/s.ER)[...,None]; eye=eye*(1-rim*.7)+np.array([40,42,42])*rim*.7
        if c.get('dome'): q=sst(.76,.88,np.hypot(ex-s.EX,ey-s.EY)/s.ER)[...,None]; eye=eye*(1-q)+(np.array(c.get('lid',(62,76,74)))*(1+.16*G(rng.normal(0,1,(E,E)).astype(np.float32),5)[...,None]*6))*q
        s.J('eye.jpg',np.clip(eye,0,255).astype(np.uint8),92)
        s.fins_tex()
    def views(s,col,xs,v,Yi):
        """背面図・腹面図の色を、面の向きに応じて側面図の色に重ねる"""
        q=s.c['views']; TH,TW=col.shape[:2]; n=500; gx=np.linspace(s.X0+.01,s.X1-.01,n); LX=np.empty((n,TH)); UP=np.empty((n,TH))
        for i,x in enumerate(gx):
            p,V,yi,_,_=s.ringmap(x); X,y,_=s.ring(x,p); dx=np.gradient(X); dy=np.gradient(y); u=np.abs(dx)/np.maximum(np.hypot(dx,dy),1e-9)*np.where(p>0,1,-1); LX[i]=np.interp(v,V,X); UP[i]=np.interp(v,V,gf(u,8))
        LX=nd.map_coordinates(LX,np.meshgrid(np.interp(xs,gx,np.arange(n)),np.arange(TH),indexing='xy'),order=1)[::-1]; UP=nd.map_coordinates(UP,np.meshgrid(np.interp(xs,gx,np.arange(n)),np.arange(TH),indexing='xy'),order=1)[::-1]; out=col.astype(np.float32); xi=np.broadcast_to(xs,(TH,TW)); s.LXm=LX
        px=(xi-80)/s.k+s.c['xr'][0]                                                   # 側面図の画素
        for g,w in(('top',sst(*q['top'].get('w',(.55,.86)),UP)),('bot',sst(*q['bot'].get('w',(.45,.80)),-UP))):
            d=q[g]; im=cv2.imread('src/'+d['img']); 
            for e in d.get('inpaint',[]): m=np.zeros(im.shape[:2],np.uint8); [cv2.ellipse(m,(int(e[0]),int(d['cy']+z*e[1])),(int(e[2]),int(e[3])),0,0,360,255,-1) for z in(1,-1)]; im=cv2.inpaint(im,m,7,cv2.INPAINT_TELEA)
            Xp=LX/s.k*d['sx'][1]; xp=d['sx'][0]+(px-s.c['xr'][0])*d['sx'][1]
            for a,b,h in d.get('fold',[]):                                                # 正中のひれを避けて外側を折り返す
                z=sst(a-8,a+8,xp)*(1-sst(b-8,b+8,xp))*h; Xp=np.where(Xp<z,2*z-Xp,Xp)
            for a,b,h,f in d.get('shift',[]): xp=np.where((xp>a)&(xp<b)&(Xp<h),b+(b-xp)*f,xp)      # 吸盤の下は後ろの腹で埋める
            t=cv2.remap(im,xp.astype(np.float32)-.5,(d['cy']+d.get('side',-1)*Xp).astype(np.float32)-.5,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32); t=cv2.GaussianBlur(t,(0,0),1.)
            hw=s.hw(xs)[None]/s.k*d['sx'][1]; w=w*(1-sst(.90,.99,Xp/np.maximum(hw,1)))*sst(*[s.c['xr'][0]+z for z in d.get('from',(4,30))],px)*(1-sst(*d.get('to',(1050,1078)),px)); w=G(w.astype(np.float32),5)
            m=(w>.25)&(w<.75); gain=np.ones(3) if m.sum()<500 else np.array([np.median(out[...,k][m])/max(np.median(t[...,k][m]),1) for k in range(3)]); print(g,'gain',gain.round(2)); t=t*(1+(gain.clip(.55,1.4)-1)*(1-sst(.35,1.,w))[...,None]); out=out*(1-w[...,None])+t*w[...,None]
        return out.clip(0,255).astype(np.uint8)
    def sheet(s,im,poly,box,sc,am,cm):
        """白背景の別画像から、ひれ1枚の色と透明度を作る。sc=元画像1画素あたりの正規化長"""
        x0,y0,x1,y1=box; a=cv2.imread('src/'+im)[y0:y1,x0:x1]; z=sc*SC; a=cv2.resize(a,None,fx=z,fy=z,interpolation=3 if z<1 else 2).astype(np.float32); m=np.zeros(a.shape[:2],np.uint8); cv2.fillPoly(m,[np.array([((x-x0)*z,(y-y0)*z) for x,y in poly],np.int32)],1,cv2.LINE_AA); br=(G(a.min(2),1.2)<247)
        m=np.clip((G((m&br).astype(np.float32),1.6)-.5)*2.6+.1,0,1); ar=np.clip(1-a.min(2)/246,0,1)[...,None]; cr=np.clip((a-(1-ar)*246)/np.maximum(ar,.02),0,255); al=ar+(1-ar)*am; cc=(cr*ar+np.array(cm,float)*(1-ar)*am)/np.maximum(al,1e-3); return np.dstack([cc,al*m[...,None]*255]).clip(0,255).astype(np.uint8)
    def gillpaint(s,col):
        g=s.c.get('gill'); col=col.copy()
        if g: col[:,-8:]=g.get('col',(24,16,60))                                       # 尾の付け根の端(ひれの中に隠れる)を、えらぶたの内側の色に使う
        return col
    def uofx(s,x):
        g=getattr(s,'G',None); return (np.asarray(x,float)-s.X0)/(s.X1-s.X0) if g is None else np.interp(x,g['ux'],g['uu'])
    def xofu(s,u):
        g=getattr(s,'G',None); return u*(s.X1-s.X0)+s.X0 if g is None else np.interp(u,g['uu'],g['ux'])
    # ---- 正面・上面の写真を、できあがった頭の立体へ投影する
    def photo_src(s):
        if hasattr(s,'_ph'): return s._ph
        s._ph={}
        for n,d in s.c['photo'].items():
            im=cv2.imread('src/'+d['img']); m=np.zeros(im.shape[:2],np.uint8); [cv2.ellipse(m,(int(e[0]),int(e[1])),(int(e[2]),int(e[3])),0,0,360,255,-1) for e in d['inpaint']]; im=cv2.inpaint(im,m,9,cv2.INPAINT_TELEA); bg=cv2.dilate((G(im.min(2),1.5)>d.get('bg',238)).astype(np.uint8),np.ones((9,9),np.uint8))
            nb,lb,st,_=cv2.connectedComponentsWithStats(bg); keep=np.isin(lb,1+np.where(st[1:,4]>8000)[0]); j=nd.distance_transform_edt(keep,return_distances=False,return_indices=True); im=np.where(keep[...,None],G(im[j[0],j[1]],3),im).astype(np.uint8)
            q=2; g=cv2.cvtColor(cv2.resize(im,None,fx=q,fy=q,interpolation=3),cv2.COLOR_BGR2GRAY).astype(np.float32); e=G(g,1.6)-G(g,8.); rim=(e>d.get('thr',3.5)).astype(np.uint8); nb,lb,st,_=cv2.connectedComponentsWithStats(rim); rim=np.isin(lb,1+np.where(st[1:,4]>70)[0]).astype(np.uint8); dd=cv2.distanceTransform(1-rim,cv2.DIST_L2,5)/q; z=np.clip(dd/d.get('r',11.),0,1); h=np.sqrt(np.clip(1-(1-z)**2,0,1)); h=cv2.resize(G(h.astype(np.float32),3.),(im.shape[1],im.shape[0]),interpolation=cv2.INTER_AREA)
            hd=np.zeros(im.shape[:2],np.float32); cv2.fillPoly(hd,[np.array(d['hd'],np.int32)],1.); mk=np.zeros(im.shape[:2],np.float32); cv2.fillPoly(mk,[np.array(d['wen'],np.int32)],1.); [cv2.fillPoly(mk,[np.array(z,np.int32)],0.) for z in d.get('smooth',[])]; s._ph[n]=(im,(h*G(mk,7)).astype(np.float32),G(hd,6))
        return s._ph
    def photo(s,x,V):
        """(x,V) → [(名前,重み,写真の列,行)]"""
        g=s.G; x=np.asarray(x,float); ij=[np.interp(x,g['xs'],np.arange(len(g['xs']))),np.clip(V,0,1)*(g['X'].shape[1]-1)]; A=lambda n:nd.map_coordinates(g[n],ij,order=1,mode="nearest"); X,y,z,ny,nz=[A(n) for n in('X','y','z','ny','nz')]; out=[]
        q=s.c['photo'].get('s')
        if q: nx=A('nx'); out.append(('s',sst(*q['w'],nx)*(1-sst(*q['to'],z))*nd.map_coordinates(s.photo_src()['s'][2],[y,z],order=1,mode='nearest'),z,y))
        d=s.c['photo']['f']; near=nd.map_coordinates(g['near'],[(y-g['y0'])/3,X/3],order=1,mode='nearest')
        a=d['cx']+X*d['s']; b=np.interp(y,d['ym'][0],d['ym'][1]); wf=sst(*d['w'],nz)*(1-sst(*d['to'],z))*(1-sst(9,24,z-near))*nd.map_coordinates(s.photo_src()['f'][2],[b,a],order=1,mode='nearest'); out.append(('f',wf,a,b)); t=s.c['photo']['t']; wt=sst(*t['w'],ny)*(1-sst(*t['to'],z))*(1-wf); a,b=t['x0'][0]+(z-t['x0'][1])/t['s'],t['cy']+X/t['s']; wt=wt*nd.map_coordinates(s.photo_src()['t'][2],[b,a],order=1,mode='nearest'); out.append(('t',wt,a,b)); return out
    def photo_h(s,x,V,base,bl=0):
        H=base
        for n,w,a,b in s.photo(x,V): H=H*(1-w)+nd.map_coordinates(G(s.photo_src()[n][1],bl) if bl else s.photo_src()[n][1],[b,a],order=1,mode='nearest')*w
        yy=s.rt_at(x,V)[1]; return H*sst(1.2,2.0,np.hypot(x-s.EX,yy-s.EY)/s.ER)
    def graft(s,x,V):
        """横向きの画像に写らない額・鼻先へ、側面の肉瘤の粒を表面の長さに沿って移植する。戻り値: 重み, 元画像の画素(列,行)"""
        q=s.c['wen']['graft']; x=np.asarray(x,float); a=(1-V)*np.interp(x,s.SX,s.ARC); L=np.r_[0,np.cumsum(np.hypot(np.diff(s.SX),np.diff(s.hw(s.SX))))]; gx=q.get('g',1.2)+q.get('gf',0.)*(1-sst(float(s.X(252)),float(s.X(325)),s.SX)); L=np.r_[0,np.cumsum(np.diff(L)*(gx[1:]+gx[:-1])/2)]; u=np.interp(x,s.SX,L); gv=np.interp(x,s.SX,gx); T,yy=s.rt_at(x,V); (x0,y0),(x1,y1)=s.PL([q['box'][:2],q['box'][2:]]); tri=lambda t,w:np.abs((t+w)%(2*w)-w)
        jx=6*np.sin(a/31+1.)+4*np.sin(a/17); jy=6*np.sin(u/37)+4*np.sin(u/19+2.); sx=x0+tri(u+jx+q.get('ph',(0,0))[0],x1-x0); sy=y0+tri(a*gv+jy*sst(0,30,a),y1-y0); X=lambda v:float(s.X(v))
        wide=1-sst(X(300),X(345),x); w1=(1-sst(38+62*wide,74+76*wide,a))*(1-sst(X(q['end'][0]),X(q['end'][1]),x)); fy=lambda v:float(s.PL([(0,v)])[0][1]); w2=(1-sst(X(262),X(290),x))*(1-sst(fy(400),fy(415),yy)); er=np.hypot(x-s.EX,yy-s.EY)/s.ER
        return np.maximum(w1,w2)*sst(1.25,1.9,er)*(1-sst(fy(402),fy(417),yy)*(1-sst(X(262),X(300),x))),sx*Q-.5,(sy-s.yo)*Q-.5
    def rt_at(s,x,V):
        """(x,V)での画像上の高さ"""
        n=200; q=np.linspace(0,1,n)
        if not hasattr(s,'_rt'): s._rt=np.stack([np.interp(q,a,b) for a,b in s.RT])
        return None,nd.map_coordinates(s._rt,[np.interp(x,s.SX,np.arange(1200)),np.clip(V,0,1)*(n-1)],order=1,mode='nearest')
    def wen(s):
        """肉瘤: 明るい細い縁で区切られた粒を、半球状に盛り上げた高さ(0〜1)"""
        if hasattr(s,'_wen'): return s._wen
        w=s.c['wen']; g=cv2.cvtColor(s.im,cv2.COLOR_BGR2GRAY).astype(np.float32); e=G(g,1.8)-G(g,9.); rim=(e>w.get('thr',5.)).astype(np.uint8); n,lb,st,_=cv2.connectedComponentsWithStats(rim); rim=np.isin(lb,1+np.where(st[1:,4]>w.get('area',90))[0]).astype(np.uint8); d=cv2.distanceTransform(1-rim,cv2.DIST_L2,5)/Q; r=w.get('r',9.); q=np.clip(d/r,0,1); h=np.sqrt(np.clip(1-(1-q)**2,0,1))
        m=np.zeros((s.H,s.W),np.uint8); cv2.fillPoly(m,[np.array([(x*Q,(y-s.yo)*Q) for x,y in s.PL(w['poly'])],np.int32)],1); er=np.hypot(s.xx-s.EX,s.yy-s.EY)/s.ER; s._wen=(G(h.astype(np.float32),3.2)*G(m.astype(np.float32),8)*sst(1.25,1.8,er)).astype(np.float32); return s._wen
    # ---------------------------------------------------------------- ひれアトラス
    def fins_tex(s):
        c=s.c; xx,yy=s.xx,s.yy; tiles={}; s.ar={}
        for f in c['fins']:
            if f['kind']=='disc':                                                     # 吸盤: 腹面図から
                q=f['sheet']; bx=q['box']; t=s.sheet(q['img'],q['poly'],bx,s.k/q['r'],f['am'],f['cm']); X=float(s.X(c['xr'][0]+(bx[0]-q['x0'])/q['r'])); Y=(bx[1]-q['cy'])*s.k/q['r']; tiles[f['n']]=t; s.ar[f['n']]=[X,Y,X+t.shape[1]/SC,Y+t.shape[0]/SC]; continue
            r=f['rect']; x0,y0=s.X(r[0]),s.Y(r[1]); x1,y1=s.X(r[2]),s.Y(r[3]); a,b,e,g=int(x0*Q),int(x1*Q),int((y0-s.yo)*Q),int((y1-s.yo)*Q); a,e=max(a,0),max(e,0); b,g=min(b,s.W),min(g,s.H); x0,y0,x1,y1=a/Q,e/Q+s.yo,b/Q,g/Q+s.yo
            m=s.mask[e:g,a:b].copy(); X,Y=xx[e:g,a:b],yy[e:g,a:b]; top,bot=s.top[:,a:b],s.bot[:,a:b]; em=[float(z) for z in s.X(f.get('embed',(0,1)))]; ins=(X>em[0])&(X<em[1]); D=f.get('deep',11)
            if f['kind']=='top': m&=Y<top+np.where(ins,D,-2.2)
            if f['kind']=='bot': m&=Y>bot-np.where(ins,D,-1.6)
            if f['kind']=='caudal': m&=(X>s.X1-20)|((X>float(s.X(f['start'])))&((Y<top+4)|(Y>bot-4)))
            if 'poly' in f: pm=np.zeros(m.shape,np.uint8); cv2.fillPoly(pm,[np.array([((p-x0)*Q,(q-y0)*Q) for p,q in s.PL(f['poly'])],np.int32)],1); m&=pm>0
            src=s.im[e:g,a:b].astype(np.float32); z=SC/Q; up=lambda q,i=2:cv2.resize(q,None,fx=z,fy=z,interpolation=i); m=np.clip((G(up(m.astype(np.float32),1),2.6)-.5)*2.4,0,1)
            C=up(src); C=np.clip(cv2.addWeighted(C,1.6,G(C,2.4),-.6,0),0,255); ar=np.clip(1-C.min(2)/246,0,1)[...,None]; ar=np.clip((246-C.min(2))/f['opaque'],0,1)[...,None] if f.get('opaque') else ar; cr=np.clip((C-(1-ar)*246)/np.maximum(ar,.02),0,255); ar=np.clip((ar-.03)*1.12,0,1); am=f.get('am',.17)
            sat=(cr.max(2)-cr.min(2))/np.maximum(cr.max(2),1); nu=((1-np.clip((sat-.25)/.3,0,1))[...,None]*(1-sst(.62,.9,ar)))*f.get('lift',0.); cr=cr*(1-nu)+np.array([140,148,146.])*nu; cm=np.array(f.get('cm',(222,226,220)),float)
            al=ar+(1-ar)*am; cc=(cr*ar+cm*(1-ar)*am)/np.maximum(al,1e-3)
            if am>.55 or f.get('solid'):                                          # 不透明なひれ: 白背景がにじむ縁は内側の色で塗る
                core=cv2.erode((m>.6).astype(np.uint8),np.ones((3,3),np.uint8),iterations=f.get('erode',3))>0; j=nd.distance_transform_edt(~core,return_distances=False,return_indices=True); fl=C[j[0],j[1]]; w_=G(core.astype(np.float32),1.)[...,None]; cc=cc*w_+G(fl,1.5)*(1-w_); C=C*w_+G(fl,1.5)*(1-w_); al=np.maximum(al,am)
            if f.get('tight'): a0=np.clip((236-up(src).min(2))/90,0,1); core=cv2.erode(((a0>.97)&(m>.6)).astype(np.uint8),np.ones((3,3),np.uint8))>0; j=nd.distance_transform_edt(~core,return_distances=False,return_indices=True); w_=G(core.astype(np.float32),.8)[...,None]; C1=up(src); cc=C1*w_+G(C1[j[0],j[1]],1.2)*(1-w_); al=a0[...,None]*1.
            if f.get('solid'): al=np.ones_like(al)*f['solid']; cc=C
            al=al*m[...,None]; cc=np.where(m[...,None]>.02,cc,cm)
            if f['kind']=='caudal': xs=np.arange(al.shape[1])/SC+x0; st=float(s.X(f['start'])); al=al*np.clip((xs-st)/20,0,1)[None,:,None]
            tiles[f['n']]=np.dstack([cc,al*255]).clip(0,255).astype(np.uint8); s.ar[f['n']]=[x0,y0,x1,y1]
        if c['pect']['mode']=='fan':
            p=c['pect']
            if 'sheet' in p:
                q=p['sheet']; bx=q['box']; z=q['r']*s.k; t=s.sheet(q['img'],q['poly'],bx,z,p['am'],p['cm']); n=t.shape[1]; t[...,3]=(t[...,3]*np.clip((np.arange(n)/SC-(q['root'][0]-bx[0])*z+22)/20,0,1)).astype(np.uint8); X=(bx[0]-q['root'][0])*z; Y=(bx[1]-q['root'][1])*z; tiles['pectoral']=t; s.ar['pectoral']=[X,Y,X+t.shape[1]/SC,Y+t.shape[0]/SC]
        if c['pect']['mode']=='fan' and 'sheet' not in c['pect']:
            L=p['len']*s.k; hb=L*np.sin(np.radians(max(abs(p['fan'][0]),abs(p['fan'][1]))))+10; t=s.fan(p,L,hb); tiles['pectoral']=t; s.ar['pectoral']=[-14.,-hb,-14.+t.shape[1]/SC,-hb+t.shape[0]/SC]
        AW=max(2048,(max(t.shape[1] for t in tiles.values())+8+3)//4*4); x=y=4; sh=0; pos={}
        for n in sorted(tiles,key=lambda n:-tiles[n].shape[0]):
            h,w=tiles[n].shape[:2]
            if x+w+4>AW: x=4; y+=sh+6; sh=0
            pos[n]=(x,y); x+=w+6; sh=max(sh,h)
        AH=int(np.ceil((y+sh+4)/256)*256); at=np.zeros((AH,AW,4),np.uint8); at[...,:3]=(200,206,204)
        for n,t in tiles.items(): X,Y=pos[n]; at[Y:Y+t.shape[0],X:X+t.shape[1]]=t; s.ar[n]+=[X,Y]
        # 透明部の色を縁から広げて黒ふちを防ぐ
        inv=at[...,3]<6; idx=nd.distance_transform_edt(inv,return_distances=False,return_indices=True); at[...,:3]=at[...,:3][idx[0],idx[1]]; at[...,:3]=at[...,:3]//4*4+2 if c.get('finres') else at[...,:3]; s.at=at; z_=c.get('finres',1.); rz=lambda i:cv2.resize(i,None,fx=z_,fy=z_,interpolation=cv2.INTER_AREA) if z_<1 else i; s.J('fins.png',rz(at))
        hf=G(cv2.cvtColor(at[...,:3],cv2.COLOR_BGR2GRAY).astype(np.float32)/255*(at[...,3]/255.).astype(np.float32),1.2)*2.2; nx,ny=np.gradient(hf,axis=1),-np.gradient(hf,axis=0); n=np.stack([nx,ny,np.ones_like(nx)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); s.J('fins_normal.jpg',rz(((n*.5+.5)*255).astype(np.uint8)[...,::-1]),88)
        A=at[...,3:]/255.; s.J('fins_dark.jpg',(at[...,:3]*A+np.array([60,40,20])*(1-A)).astype(np.uint8),85)
    def fan(s,p,L,hb):
        """胸びれ: 分枝する鰭条と膜を描く。a=付け根→先, b=前縁(-)→後縁(+)"""
        z=SC*2; w,h=int((L+30)*z),int(2*hb*z); al=np.zeros((h,w),np.float32); mem=np.zeros((h,w),np.uint8); f0,f1=np.radians(p['fan'][0]),np.radians(p['fan'][1]); n=p['rays']; bh=p.get('bh',7)
        pt=lambda th,r:((14+r*np.cos(th))*z,(hb+bh*(th-(f0+f1)/2)/((f1-f0)/2+1e-6)+r*np.sin(th))*z)
        q=np.linspace(0,1,80); pk=p.get('peak',.35); ln=lambda q:L*np.clip(1-np.where(q<pk,p.get('lead',.18)*((pk-q)/pk)**2,p.get('trail',.45)*(np.maximum(q-pk,0)/(1-pk))**1.7),.1,1)
        edge=[pt(f0+(f1-f0)*a,ln(a)*(1+.012*np.sin(a*n*2*np.pi))) for a in q]; poly=np.array([pt(f0,0)]+edge+[pt(f1,0)],np.int32); cv2.fillPoly(mem,[poly],255,cv2.LINE_AA)
        for i in range(n):
            a=(i+.3)/(n-.4); th=f0+(f1-f0)*a; R=ln(a); d=(f1-f0)/n
            for br,(r0,r1,k) in enumerate([(0,.45,1),(.45,.75,2),(.75,.985,4)]):
                for j in range(k):
                    t0=th+(((j//2)+.5)/max(k//2,1)-.5)*d*(.0 if br==0 else (0 if br==1 else .42)); t1=th+((j+.5)/k-.5)*d*(0 if br==0 else (.42 if br==1 else .72))
                    A=[pt(t0+(t1-t0)*e,R*(r0+(r1-r0)*e)) for e in np.linspace(0,1,8)]; tmp=np.zeros((h,w),np.uint8); cv2.polylines(tmp,[np.array(A,np.int32)],False,255,max(1,int(round((3.4-br*.9)*z/6*p.get('thick',1)))),cv2.LINE_AA); al=np.maximum(al,tmp/255.*(1 if i or br else 1.))
        o=lambda q:cv2.resize(q,None,fx=.5,fy=.5,interpolation=3); al=o(al); mem=o(mem.astype(np.float32)/255); a=np.arange(al.shape[1])/SC-14; root=np.clip((a+6)/14,0,1)[None]; ra=np.array(p['ray'],float); me=np.array(p['mem'],float); A=np.clip(al*p.get('raya',.75)+(1-al*p.get('raya',.75))*mem*p.get('mema',.22),0,1)
        C=(ra*(al*p.get('raya',.75))[...,None]+me*((1-al*p.get('raya',.75))*mem*p.get('mema',.22))[...,None])/np.maximum(A,1e-3)[...,None]; A=A*np.clip(mem*1.6,0,1)*root; return np.dstack([np.where(A[...,None]>.01,C,me),A*255]).clip(0,255).astype(np.uint8)
