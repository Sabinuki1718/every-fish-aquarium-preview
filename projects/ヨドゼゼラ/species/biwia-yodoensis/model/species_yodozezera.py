# ヨドゼゼラ Biwia yodoensis。座標は 1248×832 の側面図（雌 v5／雄 v1）から読んだもの
# clone の貼り付け: 標準の seamlessClone は、重なった胸びれ・腹びれの茶色を腹へ引き込むので、この種では縁をぼかした貼り付けに替える
import cv2 as _cv, numpy as _np
def _paste(sh,src,mk,ctr,_):
    h,w=mk.shape; x,y=ctr[0]-w//2,ctr[1]-h//2; q=_cv.GaussianBlur((mk>0).astype(_np.float32),(0,0),5.)[...,None]; q=_np.clip(q*2-.6,0,1); o=src.copy(); o[y:y+h,x:x+w]=(src[y:y+h,x:x+w]*(1-q)+sh*q).clip(0,255).astype(_np.uint8); return o
_cv.seamlessClone=_paste
# 模様画像の仕上げ（この種だけ）: 口の弧と、尾の付け根の不透明化
import fg as _fg
_J,_FT=_fg.Fish.J,_fg.Fish.fins_tex
def _mouth(s,a):
    """下から見て角の丸い三日月形の細い弧（形は推定）。L=中心線からの横の距離（元画像px）"""
    H,W=a.shape[:2]; a=a.astype(float); u=(_np.arange(W)+.5)/W; v=1-(_np.arange(H)+.5)/H; xs=s.xofu(u); x0,x1=float(s.X(80)),float(s.X(99))
    for i in _np.where((xs>x0)&(xs<x1))[0]:
        p,V=s.ringmap(xs[i])[:2]; lat=_np.interp(v,V,_np.abs(s.ring(xs[i],p)[0]))/s.k; x=80+(xs[i]-x0)/s.k; low=v<.45
        q=_np.abs(x-(83+10*(lat/14.5)**2)); w=1.0*_np.clip(1.3-lat/14.5,.3,1); l=_np.clip(1.5-q/w,0,1)*_np.clip((15.5-lat)/5,0,1)*low*.8
        lip=_np.exp(-((x-(83+10*(lat/14.5)**2)-2.6)/1.3)**2)*_np.clip((14-lat)/6,0,1)*low*.22          # 下唇のわずかな明るみ
        a[:,i]=a[:,i]*(1-lip[:,None])+_np.array([196,206,222.])*lip[:,None]; a[:,i]=a[:,i]*(1-l[:,None])+_np.array([52,62,92.])*l[:,None]
    return a.clip(0,255).astype(_np.uint8)
def _j(s,f,a,q=92): return _J(s,f,_mouth(s,a) if f=='body_color.jpg' and s.c['key'].startswith('yodo') else a,q)
def _ft(s):
    _FT(s); x0,y0,x1,y1,X,Y=s.ar['caudal']; h,w=int(round((y1-y0)*_fg.SC)),int(round((x1-x0)*_fg.SC)); X,Y=int(X),int(Y); t=s.at[Y:Y+h,X:X+w].astype(float); h,w=t.shape[:2]
    xs=(_np.arange(w)/_fg.SC+x0-s.X1)/s.k; ys=(_np.arange(h)/_fg.SC+y0-float(s.Y(435)))/s.k; al=t[...,3:]/255
    # 鰭の付け根に、隣り合う体の色（行ごとに拾う）を敷き、鰭条の濃淡を重ねて、不揃いに薄くする
    G=lambda q,sg:_cv.GaussianBlur(q.astype(_np.float32),(0,0),sg); Q=_fg.Q; X_=lambda x:int(float(s.X(x))*Q); rows=((_np.arange(h)/_fg.SC+y0-s.yo)*Q); lo,hi=(float(s.Y(391))-s.yo)*Q,(float(s.Y(481))-s.yo)*Q
    B=G(s.im[:,X_(984):X_(999)].astype(float),3.).mean(1); r=_np.clip(rows,lo,hi); B=_np.stack([_np.interp(r,_np.arange(len(B)),B[:,i]) for i in range(3)],-1); B=B.mean(1,keepdims=True)*.12+B*.88
    src=t[...,:3]*al+246*(1-al); ratio=_np.clip((src/_np.maximum(G(src,9.),1)).mean(2),.5,1.12)**.75
    jit=2.5*_np.sin(ys*.3)+1.5*_np.sin(ys*.71+1); e=(xs[None]-1-3*_np.cos(_np.clip(ys/50,-1.5,1.5))[:,None]-jit[:,None]*_np.clip(xs/12,0,1)[None]-22*(1-ratio))/62
    f=(1-_np.clip(e,0,1))**1.8*_fg.sst(-42,-18,xs)[None]; f=G(f*_fg.sst(lo-5,lo+9,rows)[:,None]*(1-_fg.sst(hi-9,hi+5,rows))[:,None],1.2)[...,None]*_np.clip(al/.2,0,1); a2=_np.maximum(al,f); own=t[...,:3]; tis=B[:,None]*ratio[...,None]
    m=f/_np.maximum(a2,1e-3); s.at[Y:Y+h,X:X+w]=_np.dstack([(own*(1-m)+tis*m).clip(0,255),a2*255]).astype(_np.uint8); _J(s,'fins.png',s.at)
_fg.Fish.J=_j; _fg.Fish.fins_tex=_ft
def m_yodo(a):
    S,h,s,b=a['S'],a['h'],a['s'],a['b']; w=(1-S(.10,.32,s))*S(.52,.80,b)*S(a['Y'](440),a['Y'](485),a['y']); ck=(1-S(a['X'](262),a['X'](285),a['x']))*S(a['Y'](440),a['Y'](462),a['y'])*S(.5,.8,b)
    return dict(metal=.20*w+.14*ck,rough=.5-.06*w-.04*ck,irid=.28*w+.2*ck,emis=0*w)
_yt=[(958,387.8),(972,386.8),(982,387.2),(990,390),(996,395.5),(1000,404),(1002,415)]; _yb=[(958,482.6),(972,483.),(982,482.4),(990,479.5),(996,474),(1000,466),(1002,455)]
_y=dict(sci='Biwia yodoensis',xr=(73,1191),ym=432,front=134,body=(73,1002),tailtip=1191,adult_cm=7,
 eye=(154,418.5,29.5),pupil=(152,418.5,13.8),
 mouth=dict(line=[(73,467),(83,468.8),(86,470),(89,471.6),(93,474),(97,476.4)],apex=73,corner=96,sig=[(73,.6),(97,.5)],under=80,crease=.35,inner=(60,70,98)),lipthr=232,
 tskip=[(118,300),(466,712),(930,1002)],bskip=[(118,436),(530,682),(744,912),(930,1002)],
 top=[(73,449),(74,442),(75.5,438.5),(78,433.5),(81,428.5),(86,421.5),(92,414.5),(100,406.5),(108,399.8),(116,394.3),(126,388),(136,384),(150,380),(180,372),(220,364.5),(260,357),(300,350.5),(472,340),(500,343.5),(540,349),(580,355),(620,362),(660,368.5),(700,374),(714,375.5),(915,390.4),(930,390.2),(944,389.2)]+_yt,
 bot=[(73,451),(74,458.5),(76,463.8),(80,469.5),(86,474.8),(92,479),(100,483.6),(110,488),(120,491.8),(130,494.6),(150,499),(180,504),(220,509.2),(268,513),(300,514.5),(340,516.5),(400,518.4),(440,519),(528,519),(560,517.5),(600,515),(640,513),(690,511),(744,507.5),(770,504),(800,499),(830,493),(860,488),(890,485),(914,483),(930,482),(946,482)]+_yb,
 hw=[(73,2),(74.5,9),(78,17),(84,25),(94,33.5),(110,42),(130,49),(154,54),(190,60),(230,65),(280,69),(350,72),(430,71),(520,68),(620,59.5),(720,48.5),(820,36),(900,26.5),(940,20.5),(965,14),(982,8.5),(994,3.8),(1002,.5)],
 yc=[(73,.5),(110,.55),(154,.55),(300,.55),(600,.52),(1002,.5)],
 nT=[(73,2.2),(110,2.3),(154,2.35),(280,2.15),(600,2.),(1002,2.)],nB=[(73,2.3),(110,2.6),(280,2.7),(520,2.6),(700,2.2),(900,2.),(1002,2.)],
 oper=[(236,394),(250,404),(260,420),(266,438),(265,455),(257,472),(244,488),(226,500)],opgro=1.,opamp=.45,
 hp=.013,sharp=.3,ridge=.18,gamma=.98,sat=.88,cc=.28,inset=(4,3),mat=m_yodo,eyearc=1,thr=249,
 clone=[dict(poly=[(272,476),(300,474),(330,478),(364,484),(364,540),(268,540)],d=(182,2)),dict(poly=[(356,484),(400,490),(446,498),(446,540),(356,540)],d=(96,1)),
  dict(poly=[(530,500),(560,497),(604,499),(604,540),(530,540)],d=(-76,1)),dict(poly=[(598,499),(684,502),(684,540),(598,540)],d=(100,-3)),dict(poly=[(752,494),(800,490),(852,484),(852,540),(752,540)],d=(100,-14)),dict(poly=[(846,480),(914,474),(914,540),(846,540)],d=(74,-2))])
_yf=[_F('anal','bot',(756,484,914,592),embed=(766,846),am=.36,cm=(222,228,230),bone='AnalFin',fw=.75,bend=3),
 _F('caudal','caudal',(960,288,1198,566),start=960,am=.24,cm=(218,228,232)),
 _F('pelvic','pair',(534,506,678,612),embed=(541,566),poly=[(536,514),(560,506),(662,509),(678,512),(678,612),(600,612),(560,575)],am=.36,cm=(218,228,232),base=(552,516),lat=17,splay=30),
 _F('pectoral','pair',(276,482,434,594),poly=[(279,488),(300,492),(330,497),(420,499),(434,508),(434,594),(380,594),(300,540)],am=.42,cm=(206,222,234))]
_yp=dict(mode='image',base=(289,494),axis=38,flip=0,len=150,Ad=(.52,-.10,-.85),inset=3)
_yd=lambda r,am=.2:_F('dorsal','top',r,embed=(464,700),deep=9,am=am,lift=.1,cm=(222,230,232),bone='DorsalFin',fw=.75,bend=3)
SP['yodo_f']=dict(_y,key='yodo_f',ja='ヨドゼゼラ（雌）',img='female.png',fins=[_yd((468,184,722,380))]+_yf,pect=_yp)
SP['yodo_m']=dict(_y,key='yodo_m',ja='ヨドゼゼラ（雄）',img='male.png',fins=[_yd((468,176,734,380))]+_yf,pect=_yp)
