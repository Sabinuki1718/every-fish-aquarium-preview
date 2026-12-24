"""15種のモーション。体の波・蹴りの基礎は mot.py。単位は全長=1、秒"""
import numpy as np
from mot import *
import mot
from fg import sst,K as KK
NM=[f'Spine{i}' for i in range(1,8)]+['Tail1','Tail2','Tail3']
def B(m,typ,want,q=1.):
    """見本の型から必要なクリップを取り、速さと説明をその種に合わせる。want={元の名:(新しい名,ラベル,説明,根拠,{追加})}"""
    o=[]
    for n,D,t,r,tr,ex,sc in mot.base(m,typ):
        if n not in want: continue
        nn,l,no,ba,*e=want[n]; ex={k:v for k,v in ex.items()}; ex.update(label=l,note=no,basis=ba,duration=D*q)
        for k in('kicks','puff','gill'):
            if k in ex: ex[k]=[v*q for v in ex[k]]
        if 'bubble' in ex: ex['bubble']=[[a*q,b] for a,b in ex['bubble']]
        if 'speed' in ex: ex['speed']=round(ex['speed']/q,3)
        if e: ex.update(e[0])
        o.append((nn,D*q,t*q,r,tr,ex,sc))
    return {c[0]:c for c in o}
def go(s,n,D,lab,note,basis,q=(),fps=40,pi=0,ya=0,ro=0,x=0,y=0,z=0,bend=None,spread=.1,scull=0.,fs=None,erect=.5,pel=.4,gape=0,sync=False,fins=None,scale=None,**ex):
    t=grid(D,fps) if fps else ex.pop('t'); v=lambda a:keyed(t,a) if isinstance(a,list) else a(t) if callable(a) else a+0*t
    E={k:v(b) for k,b in (bend or {}).items()}; r,tr,yy=s.pack(t,list(q),D,surge=0,extra=E); s.add(r,'Root',ax=v(pi),ay=v(ya),az=v(ro)); tr[:,0]+=v(x); tr[:,1]+=v(y); tr[:,2]+=v(z)
    s.fins(r,t,v(spread),scull=v(scull),fs=fs,erect=v(erect),pel=v(pel),sync=sync); s.follow(r,yy)
    for k,b in (fins or {}).items(): s.add(r,k,*[v(a) for a in b])
    r['Jaw']=(s.p['jaw0']+breath(t,*s.p['br'])+v(gape),0*t,0*t)
    if scale:
        for k,b in scale.items(): s.sc[k]=tuple(v(a) for a in b)
    s.out(n,D,t,r,tr,lab,note,basis,**ex); return s.clips[-1]
wave=lambda A,f,g0=.3,g=.22:{n:(lambda t,i=i:A(t)*(g0+g*i)*np.sin(T2*f*t-i*.55)) for i,n in enumerate(NM)}   # 尾へ向かう波
curl=lambda A:{n:(lambda t,i=i:A(t)*[.6,.8,1,1.1,1.1,1,.9,.8,.6,.5][i]) for i,n in enumerate(NM)}
def add2(*d):
    o={}
    for e in d:
        for k,f in e.items(): o[k]=(lambda t,a=o.get(k),b=f:(a(t) if a else 0)+b(t))
    return o
CS='魚類一般のCスタートから推定'; TB='小型カラシンの実測に基づく間欠遊泳'
def snap(s,PK,lab,note,basis,D=6.,gap=17,lg=.11,floor=None,down=0,**ex):
    """獲物を突いて食べる"""
    pi=[(0,down)]+[a for i,p in enumerate(PK) for a in((p-.35,down+(-12,10,-8)[i%3]),(p+.05,down+(-14,13,-10)[i%3]),(p+.75,down))]+[(D,down)]
    G=lambda t:gap*sum(pulse(t,p-.005,.05,.07)+.4*pulse(t,p+.18,.04,.08) for p in PK); Z=lambda t:sum(lg*sst(p-.12,p+.02,t)*(1-sst(p+.06,p+.85,t)) for p in PK); bk=lambda t:sum(win(t,p+.1,p+.45,.1,.3) for p in PK)
    if floor is not None: ex['floor']=floor
    return go(s,'Forage',D,lab,note,basis,[Kick(p-.13,.5,(-1)**i,.06,.2,0) for i,p in enumerate(PK)],50,pi=pi,z=Z,y=lambda t:-np.sin(np.radians(keyed(t,pi)))*Z(t),spread=lambda t:.1+.75*bk(t),scull=lambda t:.8-.4*bk(t),erect=lambda t:.55+.35*bk(t),pel=lambda t:.35+.5*bk(t),gape=G,**ex)
def school(s,D,kicks,lab,note,basis,**ex): s.cruise(D,kicks,lab,note,basis,partner='school',**ex); c=s.clips[-1]; s.clips[-1]=('School',)+c[1:]; return s.clips[-1]
def spawn(s,lab,note,basis,D=9.):
    """葉の裏へ仰向けに体を寄せる"""
    w=lambda t:win(t,3.0,5.6,.8,.7); return go(s,'Spawn',D,lab,note,basis,[Kick(.4,1.,1,.06,.26,0),Kick(1.5,1.,-1,.06,.26,0),Kick(7.0,.5,1,.05,.28,0)],40,pi=[(0,0),(.6,-4),(1.8,-26),(2.8,-6),(5.8,-4),(6.6,24),(7.8,4),(9,0)],ro=lambda t:172*w(t),y=[(0,0),(.8,.02),(2.8,.44),(3.4,.50),(5.6,.50),(7.8,0),(9,0)],z=[(0,0),(1,.03),(3,.18),(5.6,.24),(8.4,0),(9,0)],bend=add2(wave(lambda t:3.2*win(t,3.5,5.3,.2,.3),7,.4,.16),curl(lambda t:3*w(t))),spread=lambda t:.1+.5*w(t),scull=.7,erect=lambda t:.5+.5*w(t),pel=lambda t:.4+.5*w(t),leaf=round(.50+float(.0)+s.back,3),mid=1,partner='pair')
def rest(s,F,lab,note,basis,D=8.,sp=.7,er=.25,**ex): w=T2/D; return go(s,'Rest',D,lab,note,basis,[],25,pi=lambda t:ex.get('tilt',-2.5)+.4*np.sin(w*t),ya=[(0,0),(3,0),(4,5),(6.4,5),(7.6,0),(8,0)],ro=lambda t:1.2*np.sin(w*t),bend={'Spine5':lambda t:2.5+1.2*np.sin(w*t),'Spine6':lambda t:3+1.2*np.sin(w*t),'Tail1':lambda t:2+0*t},spread=sp,scull=.18,fs=.5,erect=lambda t:er+.25*win(t,3,4.6,.4,.8),pel=1.6,floor=F,**{k:v for k,v in ex.items() if k!='tilt'})
def hexcourt(s,F,own):
    u=lambda t:win(t,1.4,4.6,.4,.5); return go(s,'Court',8.,'求愛','縄張りの雄が、頭を産卵床に寄せて体を波打たせ、雌を誘う。',own,[Kick(.5,1.,1,.05,.4,0)],40,pi=lambda t:14*u(t),ya=[(0,0),(1.2,-10),(2.6,12),(4.2,-8),(5.6,0),(7,0)],z=[(0,0),(.4,0),(1.4,.16),(4.8,.16),(6.8,0),(7,0)],y=lambda t:.03*u(t),bend=wave(lambda t:5.5*u(t),2.,.5,.16),spread=lambda t:.55+.2*np.sin(T2*2*t)*u(t),scull=.3,erect=lambda t:.35+.8*u(t),pel=1.3,floor=F)
def lunge(s,F,name,lab,note,basis,gap=26,D=6.,X=2.,rise=.05,**ex):
    pre=lambda t:sst(X-.7,X-.12,t)*(1-sst(X-.02,X+.06,t)); rel=lambda t:sst(X-.02,X+.06,t)*(1-sst(X+.08,X+.35,t)); t=np.unique(np.round(np.r_[grid(D,30),np.arange(X-.3,X+.6,1/160)],5)); b={n:(lambda t,i=i:(9 if i<7 else -11)*(np.sin(i/6*T2) if i<7 else 1)*pre(t)+(-7*np.sin(i/6*T2*.7+.4) if i<7 else 12)*rel(t)) for i,n in enumerate(NM)}
    return go(s,name,D,lab,note,basis,[Kick(X+.05,1.,-1,.07,.2,0,down=.2)],None,t=t,pi=lambda t:-6*rel(t),y=lambda t:rise*sst(X-.02,X+.3,t)*(1-sst(X+.7,X+2.2,t)),z=lambda t:-.03*pre(t)+.34*sst(X-.01,X+.12,t)-.34*sst(X+1.2,D-.3,t),bend=b,spread=lambda t:.4*(1-win(t,X,X+.2,.05,.1))-.9*win(t,X-.02,X+.2,.05,.15)+.5*win(t,X+.35,X+.9,.1,.4),scull=.3,erect=lambda t:.35+.7*win(t,X-.4,X+1.,.3,.6),pel=lambda t:1.1-1.3*win(t,X,X+.5,.1,.4),gape=lambda t:gap*sst(X+.01,X+.065,t)*(1-sst(X+.09,X+.24,t)),slow=True,**({'floor':F} if F is not None else {}),**ex)
# ------------------------------------------------ どの種にも使える行動の型（F=底の高さ。basis は 本種/近縁種/推定 を必ず書く）
def floor_of(m,gap=.10): return round(fy(m,float(m.f.PB.max()))-gap,3)               # 腹の下に gap(全長比) だけ空けた底
def flare(s,lab,note,basis,A=58.,D=8.,**ex):
    """えらぶたを張る威嚇。species に gill=… が要る。A=開く角度"""
    assert 'Operculum_L' in s.m.ID,'species に gill=dict(pivot,hinge,col) を足す'
    g=lambda t:win(t,1.2,3.6,.18,.45)+.92*win(t,4.7,6.3,.18,.5); u=lambda t:win(t,.8,6.8,.4,.7); G,Sc=gillf(g,A)
    return go(s,'Flare',D,lab,note,basis,[],50,pi=lambda t:-5*u(t)+2*np.sin(T2*t/4),ya=lambda t:9*np.sin(T2*t/4)*u(t),ro=lambda t:3*np.sin(T2*t/4+1)*u(t),z=lambda t:.10*u(t)+.02*np.sin(T2*t/2)*u(t),y=lambda t:.012*np.sin(T2*t/4),bend=add2(curl(lambda t:3.4*np.sin(T2*t/4+.6)*u(t)),wave(lambda t:1.5+1.*u(t),1.,.3,.2)),spread=.12,scull=1.1,erect=lambda t:.1+1.1*u(t),pel=lambda t:.3+1.2*u(t),gape=lambda t:4*g(t),fins=G,scale=Sc,**ex)
def yawn(s,F,lab,note,basis,gape=27,fs=3.,**ex):
    u=lambda t:win(t,1.6,2.5,.6,.5)
    return go(s,'Yawn',5.,lab,note,basis,[],50,pi=lambda t:-9*u(t),bend=curl(lambda t:-1.6*u(t)),spread=lambda t:.15+.5*u(t),scull=lambda t:.85-.3*u(t),fs=fs,erect=lambda t:.4+.85*u(t),pel=lambda t:.35+.9*u(t),gape=lambda t:gape*u(t),**({} if F is None else dict(floor=F)),**ex)
def chafe(s,F,lab,note,basis,hits=(2.0,2.28,2.56),roll=58,fs=3.,**ex):
    """脇腹を底や石にこする"""
    a,b=hits[0]-.25,hits[-1]+.29; u=lambda t:win(t,a,b,.35,.45)
    return go(s,'Chafe',6.,lab,note,basis,[Kick(hits[0]-.3,3.,1,.075,.24,0,up=.06,down=.15)],60,ro=lambda t:roll*u(t),pi=lambda t:10*u(t),ya=[(0,0),(1.6,0),(2.9,24),(4.4,24),(5.6,0),(6,0)],y=lambda t:-.045*u(t)-.018*sum(pulse(t,p,.09,.12) for p in hits),z=[(0,-.05),(1.5,-.05),(3.0,.18),(4.2,.18),(5.8,-.05),(6,-.05)],spread=lambda t:.2-.9*u(t),scull=lambda t:.8*(1-u(t)),fs=fs,erect=lambda t:.45-.4*u(t),pel=lambda t:.4-.4*u(t),floor=F,puff=list(hits),**ex)
def eggfan(s,F,lab,note,basis,fs=3.5,ceiling=True,eggs='floor',**ex):
    """卵をあおぐ。ceiling=石の天井を出す、eggs='floor'|'ceiling' は文献どおりに"""
    f=lambda t:win(t,.8,3.6,.4,.4)+win(t,4.8,7.0,.4,.5); top=float((430.-s.m.f.PT.min())*KK)
    if ceiling: ex.update(eggs=eggs,stone=round(top+.075,3))
    return go(s,'Fan',8.,lab,note,basis,[],50,pi=-4,ya=lambda t:5*np.sin(T2*t/8),bend=wave(lambda t:.8+1.3*f(t)+2.*win(t,3.9,4.5,.1,.15),3.,-.05,.16),spread=.35,scull=lambda t:.5+.95*f(t),fs=fs,erect=-.1,pel=.8,floor=F,**ex)
def stalk(s,F,lab,note,basis,fs=3.,gape=22,**ex):
    """忍び寄って止まり、一瞬で吸い込む"""
    PK=[2.5,5.4]; st=lambda t:sum(win(t,p-1.6,p-.1,.4,.08) for p in PK); Z=[(0,0),(.4,0),(2.2,.10),(2.42,.10),(2.52,.24),(3.0,.20),(3.6,.18),(5.1,.26),(5.32,.26),(5.42,.38),(6.0,.30),(7.8,0),(8,0)]
    return go(s,'Forage',8.,lab,note,basis,[Kick(2.38,.5,1,.06,.2,0),Kick(5.28,.5,-1,.06,.2,0)],60,pi=[(0,2),(1.0,6),(2.4,13),(2.6,10),(3.4,3),(4.6,-4),(5.3,-9),(5.6,-7),(6.6,2),(8,2)],ya=[(0,0),(.8,6),(2.6,6),(3.6,-10),(5.6,-10),(7.2,0),(8,0)],z=Z,y=lambda t:.03*win(t,4.6,5.9,.6,.7),spread=lambda t:.15+.6*sum(win(t,p+.1,p+.5,.08,.3) for p in PK),scull=lambda t:.95-.35*st(t),fs=fs,erect=lambda t:.35+.35*st(t),pel=lambda t:.35+.3*st(t),gape=lambda t:gape*sum(pulse(t,p,.045,.07)+.35*pulse(t,p+.2,.04,.08) for p in PK),**({} if F is None else dict(floor=F)),**ex)
def borrow(s,typ,want,q=1.):
    """6種の型の動きを借りる。want={元の名:(新しい名,表示名,説明,根拠)}, q=長さの倍率。clips に足して返す"""
    c=B(s.m,typ,want,q); s.clips+=list(c.values()); return c
# ------------------------------------------------ 種ごと
def tet(m,**k): s=Mo(m,**k); s.back=float((m.f.PB.max()-430)*KK)+.012; return s
def rummy(m,s,b):
    c=B(m,'inpa',{'Cruise':('Cruise','泳ぎ','数回の強い蹴りと、まっすぐな滑走をくり返す。','本種と近縁種の実測（間欠遊泳）'),'Hover':('Hover','定位','中層で胸びれをあおぎ、仲間との間合いを保つ。','胸びれの動きは推定'),'Escape':('Escape','逃避','C字に曲げて反転し、連打で離れる。',CS)},.92)
    return [school(s,4.,[Kick(.1,1.,1,.09,.19,.85,26),Kick(.95,.5,-1,.085,.19,.6,-5),Kick(1.55,.5,1,.08,.19,.55,4),Kick(2.1,1.,-1,.09,.19,.85,-29),Kick(2.9,.5,1,.085,.19,.6,6),Kick(3.45,.5,-1,.08,.19,.5,-2)],'群泳','群れで向きをそろえ、蹴る瞬間に急に向きを変えて滑る。','本種の実測（向き替えと加速が同時に起こる）',fps=60),c['Cruise'],c['Hover'],snap(s,[1.3,2.8,4.5],'摂餌','漂う小さな餌を短く突く。','推定'),c['Escape']]
def bphan(m,s,b):
    c=B(m,'inpa',{'Cruise':('Cruise','泳ぎ','体高のある体で、ゆったり蹴っては止まる。','推定。'+TB),'Hover':('Hover','定位','大きな背びれを立て、胸びれで中層に留まる。','推定'),'Spar':('Spar','雄の誇示','雄どうしが黒いひれを全開にし、回りながら張り合う。','本種の雄のひれ広げの記載。回り方は推定'),'Escape':('Escape','逃避','C字に曲げて反転する。',CS)},1.15)
    return [c['Spar'],c['Cruise'],c['Hover'],snap(s,[1.4,3.0,4.6],'摂餌','中層の小動物を突いて食べる。','食性は本種、動きは推定'),c['Escape']]
def neon(m,s,q,own,food):
    c=B(m,'inpa',{'Cruise':('Cruise','泳ぎ','小さく蹴っては滑る。','推定。'+TB),'Hover':('Hover','定位','中層で胸びれをあおいで留まる。','推定'),'Escape':('Escape','逃避','C字に曲げて反転する。',CS)},q)
    k=[Kick(.1,.5,1,.082,.18*q,.5,9),Kick(.6,.5,-1,.08,.18*q,.5,-7),Kick(1.2,1.,1,.09,.18*q,.7,6),Kick(1.9,.5,-1,.08,.18*q,.5,-10),Kick(2.5,.5,1,.08,.18*q,.5,7),Kick(3.2,1.,-1,.088,.18*q,.65,-5)]
    return [school(s,4.,k,'群泳','ゆるい流れの中層を、群れでそろって進む。',own,fps=60),c['Cruise'],c['Hover'],snap(s,[1.3,2.7,4.4],'摂餌',food[0],food[1],down=food[2]),c['Escape']]
cardi=lambda m,s,b:neon(m,s,.95,'中層で群れる習性は本種の記載',('水草や落ち葉の表面にいる小動物をついばむ。','餌のとり方は本種の記載、動きは推定',14))
gneon=lambda m,s,b:neon(m,s,.82,'群れる習性は本種の記載',('ごく小さな甲殻類や虫を突く。','食性は本種、動きは推定',0))
def tri(m,s,cb,sb,first,sk,sn,sbs):
    sc=school(s,6.,sk,'群泳',sn,sbs,fps=60); sc[5]['partner']='shoal'
    c=B(m,'inpa',{'Cruise':('Cruise','泳ぎ','ひと打ちごとに短く滑る。','推定'),'Hover':('Hover','定位','中層でひれを広げて留まる。','推定'),'Escape':('Escape','逃避','C字に曲げて反転する。',CS)},1.05); u=lambda t:win(t,.8,4.6,.4,.5)
    ct=go(s,'Court',6.,'求愛','雄が雌の横に並び、ひれを張って小刻みに震える。',cb,[Kick(.3,.5,1,.05,.26,0),Kick(5.1,.5,-1,.05,.26,0)],50,ya=lambda t:6*np.sin(T2*t/3)*u(t),ro=lambda t:-8*u(t),y=lambda t:.03*np.sin(T2*t/6),z=lambda t:.10*np.sin(T2*t/6),bend=wave(lambda t:1.7*u(t),9,.4,.14),scull=.8,erect=lambda t:.5+.7*u(t),pel=lambda t:.4+.8*u(t),partner='pair')
    sp=spawn(s,'葉裏産卵','葉の裏で仰向けになり、体を震わせて卵を付ける。',sb); return [sc]+([sp,ct] if first else [ct,sp])+[c['Cruise'],c['Hover'],c['Escape']]
hetero=lambda m,s,b:tri(m,s,'近縁のエスペイの記載から推定','属の特徴として雌雄とも逆さになる記載',1,[Kick(.2,1.,1,.075,.25,.5,12),Kick(1.3,.5,-1,.065,.25,.36,-8),Kick(2.2,.5,1,.06,.25,.32,5),Kick(3.1,1.,-1,.075,.25,.5,-15),Kick(4.3,.5,1,.065,.25,.36,10),Kick(5.2,.5,-1,.055,.25,.3,-4)],'群れで向きをそろえ、軽く蹴ってはゆっくり滑る。','群れる習性は本種の記載。泳ぎの間合いと群れの間隔は推定')
espei=lambda m,s,b:tri(m,s,'本種の記載（産卵前の活発な求愛）','葉裏への産卵は本種、姿勢は属の記載',0,[Kick(.1,.5,1,.075,.22,.42,9),Kick(.8,.5,-1,.07,.22,.4,-6),Kick(1.5,1.,1,.082,.22,.6,14),Kick(2.5,.5,-1,.07,.22,.4,-12),Kick(3.2,.5,1,.07,.22,.4,7),Kick(3.9,1.,-1,.082,.22,.6,-16),Kick(4.9,.5,1,.07,.22,.4,8),Kick(5.5,.5,-1,.06,.22,.34,-4)],'中層を群れで進み、短い蹴りで細かく向きを変える。','群れる習性と泳ぐ深さは本種の記載。間合いと群れの間隔は推定')
def pgud(m,s,b):
    F=round(fy(m,b)-.20,3); c=B(m,'inpa',{'Escape':('Escape','逃避','C字に曲げて反転し、物陰へ向かう。',CS)},1.2); s.hover(6.,[Kick(1.8,.5,1,.026,.36,.04,8,down=.16),Kick(4.3,.5,-1,.026,.36,.04,-8,down=.16)],'定位','底の少し上に、胸びれを交互に動かして浮く。','底の上に浮く習性は本種の記載',floor=F,erect=.75); h=s.clips[-1]
    s.cruise(5.,[Kick(.3,.5,1,.07,.3,.32,7),Kick(1.5,1.,-1,.075,.3,.45,-8),Kick(3.0,.5,1,.07,.3,.32,6),Kick(4.0,.5,-1,.065,.3,.28,-5)],'泳ぎ','短く尾を打ち、胸びれを広げて止まる。','推定',late=1.1,floor=F); cr=s.clips[-1]; w=lambda t:T2*t/8; R=.24; f=lambda t:np.maximum(0,np.sin(T2*t/2))**2
    ct=go(s,'Court',8.,'求愛','巣穴の前で輪を描き、胸びれとひれを広げて雌を誘う。','本種の記載（輪を描く泳ぎ、ひれの誇示）',[Kick(i+.2,.5,(-1)**i,.045,.32,0,down=.15) for i in range(8)],40,ya=lambda t:np.degrees(w(t)),ro=-8,x=lambda t:-R*np.cos(w(t)),z=lambda t:R*np.sin(w(t)),y=lambda t:.015*np.sin(2*w(t)),bend=add2(curl(lambda t:-2.6+0*t),wave(lambda t:1.4*f(t),7,.4,.14)),spread=lambda t:.35+.8*f(t),scull=.5,erect=lambda t:.7+.6*f(t),pel=1.,floor=F,hole=.0)
    fa=go(s,'Fan',6.,'卵の世話','雄が巣で卵の前に留まり、胸びれで水を送る。','本種の記載（雄が守り、あおぐ）',[],40,pi=-6,ya=lambda t:4*np.sin(T2*t/6),y=lambda t:F+.20+.006*np.sin(T2*t/3),bend=wave(lambda t:1.6+0*t,1.5,.3,.14),spread=.35,scull=1.35,fs=4.,erect=.8,pel=1.1,floor=F)
    return [h,ct,fa,snap(s,[1.5,3.2,4.7],'摂餌','小動物を吸い込んで食べる。','吸い込み摂餌は本種の記載、動きは推定',down=12,floor=F),cr,c['Escape']]
def oto(m,s,b):
    F=round(fy(m,b)-.030,3); G=lambda t:4*(.5-.5*np.cos(T2*3*t))
    gr=go(s,'Graze',8.,'藻はみ','吸盤の口で張り付き、藻をこそげながら少しずつ進む。','藻を食べ続ける習性は本種、口の速さは推定',[Kick(2.6,.5,1,.04,.24,0,down=.12),Kick(5.4,.5,-1,.04,.24,0,down=.12)],40,pi=lambda t:4+.7*np.sin(T2*3*t),ya=[(0,-10),(2.6,-10),(2.9,9),(5.4,9),(5.8,-10),(8,-10)],z=[(0,-.07),(2.6,-.03),(2.9,.02),(5.4,.06),(5.8,.02),(8,-.07)],spread=.8,scull=.12,erect=.35,pel=1.8,gape=G,floor=F); re=rest(s,F,'吸着','葉や石に口で張り付いて休む。','吸い付く習性は属の記載',tilt=2.)
    c=B(m,'cory',{'Cruise':('Cruise','移動','数回すばやく尾を打ち、次の葉や石へ移る。','推定',{'floor':F-.12}),'AirGulp':('AirGulp','空気呼吸','水面へ上がり、空気を飲んで戻る。','属の空気呼吸能力の記載。動きは近縁ナマズから推定',{'floor':F}),'Escape':('Escape','逃避','はじけるように離れ、底すれすれを走る。',CS,{'floor':F})}); a=c['AirGulp']; a[5].pop('bubble',None)
    return [gr,re,c['Cruise'],a,c['Escape']]
def aji(m,s,b):
    s=Mo(m,lo=.16,a=.45,b=.92,fs=1.,br=(1.,2.),dsc=.35,stroke=10,tau=1.6,dsw=.6); T=.34; k=[Kick(i*1.36+.05,3.,1,.062,T,.55,0,up=.06,down=.08) for i in range(3)]; k[0].yaw=5; k[1].yaw=-8; k[2].yaw=3
    sc=school(s,4.08/1.02,[Kick(.05,3.,1,.062,.32,.8,5,up=.06,down=.08),Kick(1.35,3.,1,.062,.32,.8,-8,up=.06,down=.08),Kick(2.7,3.,1,.062,.32,.8,3,up=.06,down=.08)],'群泳','尾を細かく打ち続け、群れで同じ向きに進む。','群れる習性は本種、尾の打ち方はアジ型遊泳の一般則',fps=60,late=.15)
    s.cruise(6.,[Kick(.2,2.,1,.055,.36,.5,6,up=.08),Kick(2.1,1.,-1,.05,.36,.3,-9,up=.08),Kick(3.6,2.,1,.055,.36,.5,7,up=.08),Kick(5.2,.5,-1,.045,.36,.15,-4,up=.08)],'瀬でゆったり','居着きの魚が、岩礁のまわりをゆっくり泳ぐ。','岩礁に居着く型の記載、速さは推定',late=.5); cr=s.clips[-1]
    fo=snap(s,[1.2,2.6,4.2],'摂餌','口を筒のように突き出し、小さな餌を吸う。口の伸びは表現していない。','推定',gap=24,lg=.16); s.escape('逃避','一気に加速して離れる。瞬発の速さが特徴。','稚魚で瞬発遊泳が速いという記載。形は一般則',s1=.03,s2=.038,ang=74,T=.10,beats=4.,A=.10,go=.75,E=.6)
    return [sc,cr,fo,s.clips[-1]]
def hexa(m,s,b,kind):
    s=Mo(m,lo=.34,a=.18,b=.74,fs=1.,br=(.5,3.),dsc=.45,stroke=20,dsw=.4,tau=.8); F=round(fy(m,b)-.028,3); A=kind=='aina'
    re=rest(s,F,'着底',('岩のすき間に身を寄せ、' if A else '海藻の間で、')+'胸びれを広げて体を支える。',('岩のすき間に潜む習性は本種、姿勢は推定' if A else '藻場の底生生活は本種、姿勢は推定'),sp=.85); T=.55 if A else .46
    s.cruise(6.,[Kick(.3,1.5,1,.08,T,.5,8,up=.08,down=.2),Kick(2.3,1.,-1,.078,T,.35,-12,up=.08,down=.2),Kick(4.0,1.5,1,.08,T,.5,6,up=.08,down=.2),Kick(5.4,.5,-1,.06,T,.15,-2,up=.08,down=.1)],'底を移動','長い体をくねらせて進み、胸びれを開いて止まる。','推定',late=1.2,pecfs=1.,floor=F-.07); cr=s.clips[-1]
    ct=hexcourt(s,F-.02,'本種の水中映像の記載（突進と体の波打ち）'); s.escape('逃避','C字に曲げて反転し、物陰へ走る。',CS,s1=.036,s2=.045,ang=96,T=.15,beats=2.5,A=.12,go=.55,floor0=True,floor=F-.03); es=s.clips[-1]
    if A: x=lunge(s,F-.02,'Forage','捕食','上から落ちてくる餌に反応し、飛び出して吸い込む。','落ちる餌に強く反応する記載、速さは推定',rise=.12)
    else: x=lunge(s,F-.02,'Guard','縄張りの突進','卵を守る雄が、近づいた相手へ突進する。','雄の縄張りと卵保護は本種、動きは推定',gap=14,rise=.02)
    return [re,cr,x,ct,es]
aina=lambda m,s,b:hexa(m,s,b,'aina'); kujime=lambda m,s,b:hexa(m,s,b,'kujime')
def mejina(m,s,b):
    s=Mo(m,lo=.18,a=.36,b=.88,fs=1.,br=(1.,2.4),dsc=.45,stroke=20,dsw=.35,tau=1.3); T=.5; k=lambda a:[Kick(.2,1.5,1,.07,T,.42,6,up=.08,down=.15),Kick(2.0,1.,-1,.068,T,.3,-9,up=.08,down=.15),Kick(3.4,1.5,1,.07,T,.42,7,up=.08,down=.15),Kick(5.2,.5,-1,.055,T,.14,-4,up=.08,down=.15)]
    sc=school(s,6.,k(1),'群れ','潮の通る磯で、ゆるい群れをつくって泳ぐ。','群れる習性は本種、速さは推定',late=.7,pec=.4,pecfs=1.); s.hover(6.,[Kick(2.,.5,1,.022,.6,.03,8,down=.25),Kick(4.6,.5,-1,.022,.6,.03,-8,down=.25)],'定位','胸びれをこいで、岩のそばに留まる。','推定',erect=.5); h=s.clips[-1]
    PK=[1.1,2.0,3.6,4.5]; F=round(-s.dsn*np.sin(np.radians(42))-.02,3); n=lambda t:sum(win(t,p,p+.35,.08,.15) for p in PK); gr=go(s,'Graze',6.,'藻はみ','頭を下げ、岩の海藻を続けてかみ取る。','冬に海藻を好む食性は本種、動きは推定',[Kick(2.7,1.,1,.05,.4,0)],40,pi=[(0,10),(.8,42),(2.4,40),(3.0,20),(3.4,43),(5.0,40),(5.7,10),(6,10)],ya=[(0,0),(2.5,0),(3.1,-18),(5.1,-18),(5.8,0),(6,0)],z=lambda t:.03*n(t),bend=wave(lambda t:2.5*n(t),3,.3,.14),spread=lambda t:.3+.4*n(t),scull=.8,erect=.45,pel=.6,gape=lambda t:13*n(t)*(.5-.5*np.cos(T2*4*t)),floor=F); s.escape('逃避','C字に曲げて反転し、力強く離れる。',CS,s1=.036,s2=.046,ang=84,T=.15,A=.11,go=.55); return [sc,gr,h,s.clips[-1]]
def ito(m,s,b):
    s=Mo(m,lo=.3,a=.2,b=.72,fs=2.,br=(1.,3.),dsc=.30,stroke=16,dsw=.6,tau=.6); F=round(fy(m,b)-.022,3); H=round(float(m.bp[0][2])-s.p.get('hz',.52),3)
    wa=go(s,'Watch',8.,'見張り','巣穴の入口で体を支え、周りを警戒する。','本種の記載（巣穴の出入口に定位）',[],25,pi=-7,ya=[(0,0),(2,0),(2.5,14),(4.4,14),(5,-10),(7,-10),(7.7,0),(8,0)],bend={'Spine5':lambda t:1.5*np.sin(T2*t/4),'Tail1':lambda t:2*np.sin(T2*t/4)},spread=.75,scull=.15,erect=lambda t:.35+.8*win(t,2.4,5.6,.4,.6),pel=1.5,floor=F,hole=H); u=lambda t:win(t,1.,1.9,.08,.12)+win(t,2.8,3.9,.08,.12)
    si=go(s,'Signal',6.,'尾の合図','危険が近づくと尾びれを震わせ、エビに知らせる。','本種の記載。震えの速さは推定',[],60,pi=-6,ya=lambda t:5*win(t,.9,4.2,.3,.6),bend={'Spine6':lambda t:2*u(t)*np.sin(T2*7*t),'Spine7':lambda t:4*u(t)*np.sin(T2*7*t-.4),'Tail1':lambda t:8*u(t)*np.sin(T2*7*t-.8),'Tail2':lambda t:11*u(t)*np.sin(T2*7*t-1.3),'Tail3':lambda t:9*u(t)*np.sin(T2*7*t-1.8)},spread=.75,scull=.15,erect=lambda t:.5+.8*win(t,.8,4.4,.2,.6),pel=1.5,floor=F,hole=H)
    t=np.unique(np.round(np.r_[grid(9.,30),np.arange(.9,2.6,1/90)],5)); re=go(s,'Retreat',9.,'巣穴へ退避','さらに危険が迫ると反転し、頭から巣穴へ飛び込む。しばらくして戻る。','本種の記載。入り方は推定',[Kick(1.02,.5,1,.10,.14,0,up=.02,down=.06),Kick(1.3,3.,1,.085,.13,0,down=.15),Kick(6.0,3.,-1,.05,.3,0,up=.1,down=.2)],None,t=t,pi=lambda t:-6+0*t+keyed(t,[(0,0),(1.15,0),(1.45,40),(2.1,36),(5.2,36),(5.4,-16),(6.8,-8),(7.8,0),(9,0)]),ya=[(0,0),(1.0,0),(1.28,172),(4.2,180),(5.0,360),(9,360)],y=[(0,0),(1.2,0),(1.5,-.02),(1.95,-.34),(5.3,-.34),(6.9,0),(9,0)],z=[(0,0),(1.05,0),(1.45,-.22),(1.95,-.62),(5.3,-.62),(7.0,0),(9,0)],bend=curl(lambda t:15*pulse(t,1.1,.08,.12)),spread=lambda t:.75*(1-win(t,1.05,6.3,.1,.5))-.9*win(t,1.1,2.4,.1,.5),scull=.2,erect=lambda t:.5-1.2*win(t,1.05,6.2,.12,.5),pel=lambda t:1.5-1.8*win(t,1.1,6.0,.1,.5),floor=F,hole=H,puff=[1.55,1.8,6.0],big=1)
    fe=snap(s,[1.5,3.2,4.6],'摂餌','流れてくる動物プランクトンを、伸び上がってくわえる。','餌は本種の記載、動きは推定',gap=18,lg=.07,down=-10,floor=F); fe[5]['hole']=H; g=lambda t:win(t,1.2,3.6,.3,.4); th=go(s,'Threat',6.,'威嚇','糸状の背びれを立て、口を大きく開ける。','推定（近縁の共生ハゼの観察を参考）',[],40,pi=lambda t:-8-6*g(t),z=lambda t:.05*g(t),spread=lambda t:.75+.3*g(t),scull=.15,erect=lambda t:.4+.95*g(t),pel=1.5,gape=lambda t:24*g(t),floor=F,hole=H); return [wa,si,re,fe,th]
def hao(m,s,b):
    s=Mo(m,lo=.24,a=.25,b=.8,fs=1.,br=(.5,3.4),dsc=.42,stroke=22,dsw=.35,tau=.7); F=round(fy(m,b)-.03,3); re=rest(s,F,'着底','昼は物陰で、大きな胸びれで体を支えてじっとする。','夜行性と昼の休息は本種、姿勢は推定',sp=.8,er=.2); g=lambda t:win(t,1.0,4.4,.15,.6)
    th=go(s,'Threat',6.,'毒棘を立てる','危険を感じると、背びれの棘をまっすぐ立てて身構える。','棘を立てる行動の記載。姿勢は推定',[],40,pi=lambda t:-3+9*g(t),ro=lambda t:10*g(t),bend=curl(lambda t:3.5*g(t)),spread=lambda t:.8+.25*g(t),scull=.15,erect=lambda t:.1+1.25*g(t),pel=1.6,floor=F)
    s.cruise(6.,[Kick(.4,.5,1,.06,.5,.2,9,down=.2),Kick(1.7,1.,-1,.065,.5,.25,-12,down=.2),Kick(3.3,.5,1,.06,.5,.2,8,down=.2),Kick(4.6,.5,-1,.06,.5,.2,-5,down=.2)],'夜の移動','胸びれを広げ、底すれすれをゆっくり泳ぐ。','夜行性は本種、泳ぎは推定',late=1.4,pec=.5,pecfs=1.,floor=F-.05); cr=s.clips[-1]
    ct=go(s,'Court',8.,'産卵上昇','日没のころ、雌雄が並んで底から泳ぎ上がり、放卵放精する。','本種の水中観察（底から20〜100cm上昇）',[Kick(2.2,4.,1,.075,.34,0,up=.1,down=.2),Kick(5.2,1.5,-1,.05,.5,0,up=.1,down=.2)],40,pi=[(0,-3),(1.8,-3),(2.5,-48),(3.6,-46),(4.1,-10),(5.0,22),(6.8,4),(7.4,-3),(8,-3)],y=[(0,0),(2.1,0),(3.8,.95),(4.3,.95),(7.2,0),(8,0)],z=[(0,0),(2.2,0),(3.8,.30),(4.4,.32),(7.4,0),(8,0)],bend=wave(lambda t:2.4*win(t,3.7,4.3,.15,.2),8,.4,.15),spread=lambda t:.8-1.3*win(t,2.3,3.7,.3,.3),scull=.4,erect=lambda t:.3+.6*win(t,3.4,4.6,.3,.5),pel=lambda t:1.6-1.5*win(t,2.2,6.8,.3,.5),floor=F,mid=1,partner='pair')
    fo=lunge(s,F,'Forage','捕食','近づいた小さな甲殻類へ飛びつき、吸い込む。','食性は本種、速さは推定',gap=22,rise=.03); s.escape('逃避','C字に曲げて反転し、短く離れる。',CS,s1=.028,s2=.036,ang=88,T=.13,beats=2.,A=.11,go=.45,floor0=True,floor=F-.02); return [re,th,cr,fo,ct,s.clips[-1]]
def kusa(m,s,b):
    s=Mo(m,lo=.10,a=.62,b=.98,fs=3.,br=(1.,2.),dsc=.85,stroke=22,dsw=0.,tau=.8); F=round(fy(m,b)-.12,3); fl=lambda A,f=4.:{'DorsalFin':(0,0,lambda t:A(t)*np.sin(T2*f*t)),'AnalFin':(0,0,lambda t:-A(t)*np.sin(T2*f*t))}
    tail=lambda A:{n:(lambda t,i=i:A(t)*[4,7,9][i]*np.sin(T2*t/2-.5*i)) for i,n in enumerate(['Tail1','Tail2','Tail3'])}
    cr=go(s,'Cruise',6.,'泳ぎ','背びれと尻びれを左右にあおいで進む。尾は舵に使う。','フグ類の泳ぎの記載（背・尻びれで推進）',[],60,pi=lambda t:1.5*np.sin(T2*t/6),ya=lambda t:7*np.sin(T2*t/6),y=lambda t:.015*np.sin(T2*t/3),bend=tail(lambda t:.6+0*t),spread=.2,scull=.9,erect=.9,fins=fl(lambda t:38+0*t),speed=.5,floor=F)
    ho=go(s,'Hover',6.,'定位','胸びれも小刻みに動かし、その場で向きを変える。','推定',[],60,ya=lambda t:28*np.sin(T2*t/6),y=lambda t:.012*np.sin(T2*t/3),bend=tail(lambda t:.8+0*t),spread=.25,scull=1.1,erect=.9,fins=fl(lambda t:24+0*t,3.),floor=F); g=lambda t:win(t,1.6,5.4,.8,1.2); S=lambda a:(lambda t:1+a*g(t)*(1+.0*t))
    inf=go(s,'Inflate',8.,'膨らむ','危険を感じると水を飲み込み、腹を丸く膨らませる。','フグ科の膨張嚢の記載。大きさと速さは推定',[],50,pi=lambda t:-6*g(t),ya=lambda t:6*np.sin(T2*t/4)*g(t),bend=tail(lambda t:1.2*(1-.4*g(t))),spread=lambda t:.25+.5*g(t),scull=lambda t:1-.2*g(t),erect=.9,gape=lambda t:9*win(t,1.0,2.6,.2,.3)*(.5-.5*np.cos(T2*3*t)),fins=fl(lambda t:26+8*g(t)),scale={'Belly':(S(.55),S(.80),S(.12))},floor=round(F-.10,3))
    PK=[1.3,2.0,3.9,4.6]; n=lambda t:sum(win(t,p,p+.4,.06,.12) for p in PK); F2=round(-s.dsn*np.sin(np.radians(38))-.03,3); bi=go(s,'Forage',6.,'かじる','くちばし状の歯で、底の餌を続けてかじる。','歯の形は本種群の記載、動きは推定',[],50,pi=[(0,8),(1.0,38),(2.8,36),(3.3,18),(3.7,39),(5.2,34),(5.8,8),(6,8)],ya=[(0,0),(2.8,0),(3.5,-16),(5.2,-16),(5.8,0),(6,0)],z=lambda t:.02*n(t),bend=tail(lambda t:.6+0*t),spread=.3,scull=1.,erect=.9,gape=lambda t:14*n(t)*(.5-.5*np.cos(T2*5*t)),fins=fl(lambda t:26+0*t),floor=F2)
    c=B(m,'kisu',{'Burrow':('Bury','潜砂','体を振って砂に潜り、しばらくして出てくる。','同属マフグが頭だけ出して砂に潜った水族館の記録。動きは推定')},1.15); s.escape('逃避','ふだんは使わない尾を連打して離れる。','推定',s1=.04,s2=.05,ang=62,T=.16,beats=3.,A=.10,go=.5); return [cr,ho,inf,bi,c['Bury'],s.clips[-1]]
def monte(m,s,b):
    c=B(m,'sword',{'Hover':('Hover','定位','胸びれであおいで留まる。長い剣は静かに垂れる。','胸びれの動きは推定'),'Forage':('Forage','藻はみ','頭を下げ、石や水草の藻を続けてかじり取る。','藻をよく食べる点は本種の記載、動きは推定'),'Escape':('Escape','逃避','C字に曲げて反転し、尾を連打する。','近縁のグリーンソードテールの逃避実験から推定')},1.05)
    T=.29; s.cruise(6.,[Kick(.2,1.,1,.075,T,.42,6),Kick(1.2,.5,-1,.07,T,.30,-8),Kick(2.1,1.,1,.078,T,.42,5),Kick(3.2,.5,-1,.07,T,.30,-6),Kick(4.0,1.5,1,.08,T,.52,7),Kick(5.2,.5,-1,.066,T,.28,-4)],'泳ぎ','長い剣を引いて進む。剣は尾びれに遅れて大きくしなる。','剣が長いほど泳ぎの負担が増えるという本種の実測。打つ速さは推定'); cr=s.clips[-1]
    L=[(1.7,1),(3.1,-1),(4.5,1)]; bk=lambda t:sum(pulse(t,p,.16,.55) for p,_ in L); sg=lambda t:sum(g*pulse(t,p,.18,.7) for p,g in L); w=lambda t:win(t,.8,5.6,.5,.7)
    zz=[(0,0),(1.2,.12),(1.5,.13),(1.72,-.12),(2.6,-.05),(2.92,-.04),(3.12,-.31),(4.0,-.22),(4.32,-.22),(4.52,-.48),(5.6,-.42),(7.4,0),(8,0)]
    b=add2(curl(lambda t:-5.5*sg(t)),wave(lambda t:1.5*w(t)*(1-bk(t)),6,.3,.18)); b['Sword1']=lambda t:-15*sg(t); b['Sword2']=lambda t:-17*sg(t); b['Head']=lambda t:4*sg(t)
    ct=go(s,'Court',8.,'求愛','背びれを帆のように全開にし、剣を振りかざして、素早い後ろ跳びと斜めの突きをくり返す。','本種の求愛の記載。跳ぶ距離と間合いは推定',[Kick(.4,1.,1,.06,T,0),Kick(6.0,1.,-1,.06,T,0)],50,ya=lambda t:30*sg(t),ro=lambda t:-13*sg(t),pi=lambda t:-9*bk(t)+3*w(t),z=zz,y=lambda t:.035*bk(t),bend=b,spread=lambda t:.15+.7*bk(t),scull=lambda t:.6+.3*w(t),erect=lambda t:.3+1.1*w(t),pel=lambda t:.4+.8*w(t),fins={'AnalFin':(lambda t:-16*pulse(t,5.0,.2,.4),0,0)})
    u=lambda t:win(t,.7,5.0,.5,.6); q=lambda t:win(t,2.1,3.7,.2,.3)
    sp=go(s,'Spar',6.,'雄の張り合い','雄どうしが横に並び、背びれを張って剣をしならせ、体を震わせる。','雄どうしが嫌い合い、誇示で争う点は本種の記載。姿勢は推定',[],50,ro=lambda t:-9*u(t),pi=lambda t:-5*u(t),x=lambda t:.03*u(t),bend={**add2(curl(lambda t:3.6*u(t)*np.sin(T2*t/3)),wave(lambda t:1.8*q(t),8,.3,.2)),'Sword1':lambda t:9*u(t)*np.sin(T2*t/3-.6),'Sword2':lambda t:11*u(t)*np.sin(T2*t/3-1.)},spread=.2,scull=.6,erect=lambda t:.35+1.05*u(t),pel=lambda t:.4+.9*u(t),partner='lateral')
    return [ct,sp,cr,c['Hover'],c['Forage'],c['Escape']]
def ranchu(m,s,b):
    f=m.f; dz=s.dsn; my=float(f.my(f.X0+10)-430)*KK; low=lambda d:dz*np.sin(np.radians(d))+my*np.cos(np.radians(d)); T=.34; own='卵型の金魚（背びれのない型）の遊泳実測'; adds=[]
    def wob(c,ks,A=5.,Y=2.2,T=T):
        t=c[2]; D=c[1]; e=np.clip(sum(k.f(t-o) for k in ks for o in(-D,0,D)),0,1); s.add(c[3],'Root',az=A*e*np.sin(T2*t/T+.6),ay=Y*e*np.sin(T2*t/T)); return c
    def tail(c):
        t=c[2]; r=c[3]; D=c[1]; a=sum(np.broadcast_to(r[n][1],t.shape) for n in('Tail1','Tail2') if n in r); v=np.abs(np.gradient(a,t)); g=np.linspace(0,D,int(D*60)+1); v=np.interp(g,t,v); k=np.hanning(15)/np.hanning(15).sum(); v=np.interp(t,g,np.convolve(np.r_[v[-31:-1],v,v[1:31]],k,'same')[30:30+len(v)]); v[-1]=v[0]; o=7+3*np.sin(T2*2*t/D)-20*np.clip(v/260,0,1); lag=np.interp((t-.05)%D,t,a)
        for q,n in((1,'L'),(-1,'R')): r['TailFin_'+n]=(1.6*np.sin(T2*3*t/D+q*.5),-q*o-.22*lag,q*(2+.35*o))
        return c
    k=[Kick(.2,4.,1,.095,T,.42,8),Kick(2.0,2.,-1,.085,T,.26,-14),Kick(3.4,4.5,1,.095,T,.46,10),Kick(5.3,1.,-1,.075,T,.14,-4)]
    s.cruise(6.,k,'泳ぎ','丸い体を左右に揺らし、尾を小刻みに振ってよたよた進む。',own+'。小刻みな尾振り、短い歩幅、横揺れ',pec=.45,late=.7,roll=1.); cr=wob(s.clips[-1],k)
    k2=[Kick(1.6,1.,1,.035,.5,.03,9,down=.2),Kick(4.2,1.,-1,.035,.5,.03,-9,down=.2)]; s.hover(6.,k2,'定位','胸びれを交互にあおぎ、ふらつく体を立て直しながら浮く。','背びれがないと横に傾きやすいという解説。動きは推定',spread=.3,drift=1.3,pitch=3.); hv=s.clips[-1]; s.add(hv[3],'Root',az=3.2*np.sin(T2*hv[2]*.5)+1.4*np.sin(T2*hv[2]*1.))
    P=[1.6,2.9,5.0]; n=lambda t:sum(win(t,p,p+.5,.08,.15) for p in P); sf=lambda t:sum(win(t,p+.6,p+1.1,.1,.15) for p in P); pk=[(0,14),(1.2,46),(3.6,42),(4.2,30),(4.9,46),(5.7,42),(7.2,14),(8,14)]; F=round(-float(low(46))-.004,3)
    fg=go(s,'Forage',8.,'底の餌探し','頭を下げて砂ごと吸い込み、口の中で餌をより分けて、砂を吐き出す。','底の餌と砂を口の中で選り分ける金魚の研究。姿勢は推定',[Kick(3.8,1.5,1,.06,.42,0,down=.15),Kick(6.4,1.,-1,.05,.42,0,down=.15)],40,pi=pk,y=lambda t:(F+.004+low(keyed(t,pk)))*1.-.0*t,ya=[(0,0),(3.7,0),(4.4,-24),(6.0,-24),(7.4,0),(8,0)],z=lambda t:.025*n(t),bend=wave(lambda t:1.6+0*t,1,.4,.2),spread=lambda t:.35+.35*n(t),scull=.9,pel=.7,gape=lambda t:17*n(t)*(.5-.5*np.cos(T2*3*t))+6*sf(t)*(.5-.5*np.cos(T2*5*t)),floor=F,puff=P,gill=[p+.8 for p in P])
    H=.62; ps=[(0,4),(.8,-6),(1.6,-46),(3.0,-58),(5.4,-58),(6.1,6),(7.2,8),(8,4)]; G=[3.2,4.0,4.8]; gg=lambda t:sum(win(t,p,p+.14,.08,.14) for p in G)
    k4=[Kick(.9,4.,1,.09,.36,0,down=.1),Kick(6.2,1.,-1,.05,.45,0,down=.15)]; yy=lambda t:H*(sst(.9,2.9,t)-sst(5.6,7.7,t))+.012*gg(t); fd=go(s,'Surface',8.,'水面の餌','水面まで泳ぎ上がり、口先を出して浮いた餌をぱくぱく吸う。','水面でも底でも吸い込んで食べる金魚の研究。動きは推定',k4,40,pi=ps,y=yy,z=lambda t:.10*(sst(1,2.9,t)-sst(5.8,7.8,t)),ro=lambda t:3*np.sin(T2*t/2),spread=.35,scull=1.,pel=.5,gape=lambda t:20*gg(t),surface=round(H-dz*np.sin(np.radians(-58))-my*np.cos(np.radians(58))-.010,3),mid=1); wob(fd,k4[:1],4.,1.8,.36)
    U=[1.5,2.6,4.4,5.5]; nd=lambda t:sum(pulse(t,p,.12,.4) for p in U); k5=[Kick(.1,6.,1,.095,.32,.2,0),Kick(2.3,5.,-1,.10,.30,.2,0),Kick(4.2,5.,1,.10,.30,.2,0),Kick(6.2,4.5,-1,.09,.34,.15,0)]
    ch=go(s,'Chase',8.,'追尾','産卵期の雄が雌の後ろにつき、鼻先で腹や尾の付け根をつつきながら追う。','雄が雌を追い、つつく金魚の産卵行動の記載。距離は推定',k5,50,z=lambda t:.05*np.sin(T2*t/4)+.085*nd(t),y=lambda t:.02*np.sin(T2*t/4+1)+.03*nd(t),pi=lambda t:-7*nd(t),ya=lambda t:5*np.sin(T2*t/4)+0*t,spread=lambda t:.2-.5*nd(t),scull=.6,pel=.4,partner='chase'); wob(ch,k5,4.5,1.8,.31)
    s.escape('逃避','曲がりも出足も鈍く、体を揺らして離れる。','卵型の金魚の実測（急発進の加速は普通の金魚の約7分の1）',s1=.075,s2=.095,ang=62,yaw=30,beats=3.5,T=.20,A=.105,go=.34); es=s.clips[-1]
    return [tail(c) for c in(cr,hv,fg,fd,ch,es)]
def ruri(m,s,b):
    s=Mo(m,lo=.28,a=.22,b=.75,fs=2.,br=(1.,3.),dsc=.30,stroke=15,dsw=.5,tau=.35); F=-.106; dz=s.dsn; my=float(m.f.my(m.f.X0+8)-430)*KK; low=lambda d:dz*np.sin(np.radians(d))+my*np.cos(np.radians(d))
    g=lambda t:win(t,2.2,3.6,.4,.6)+.7*win(t,5.6,6.6,.3,.5); af={'AnalFin':(1,.42,1)}
    ho=go(s,'Hold',8.,'急流で吸着','吸盤状の腹びれで石に張り付き、胸びれを広げて流れに耐える。尾だけが流れになびく。','急流にすむ点は本種の原記載、吸着はハゼ類の吸盤の研究。姿勢は推定',[],30,pi=lambda t:-2.5+.5*g(t),ya=lambda t:1.5*np.sin(T2*t/4)*g(t),bend=wave(lambda t:.9+1.3*g(t),1.5,-.25,.2),spread=lambda t:.85-.25*g(t),scull=.08,erect=lambda t:.12+.05*g(t),pel=1.7,scale=af,floor=F,flow=.9)
    P=[.6,1.7,3.6,4.5]; dd=[.26,.20,.34,.16]; V=sum(dd)/6; cum=lambda t:sum(a*sst(p,p+.42,t) for a,p in zip(dd,P)); hop=lambda t:sum(win(t,p+.04,p+.30,.05,.12) for p in P)
    mv=go(s,'Dash',6.,'瀬の移動','尾をひと打ちして石から石へ短く跳び、すぐ吸い付いて止まる。','底生のハゼの一般的な動きから推定',[Kick(.55,1.,1,.085,.2,0,down=.1),Kick(1.65,.5,-1,.08,.2,0,down=.1),Kick(3.55,1.5,1,.09,.19,0,down=.1),Kick(4.45,.5,-1,.08,.2,0,down=.1)],60,pi=lambda t:-2.5-1.2*hop(t),ya=[(0,0),(.55,0),(.8,14),(1.6,14),(1.9,-10),(3.5,-10),(3.8,8),(4.4,8),(4.7,0),(6,0)],y=lambda t:.035*hop(t),z=lambda t:cum(t)-V*t-.05,spread=lambda t:.8-1.75*hop(t),scull=.1,erect=lambda t:.35+.45*win(t,2.3,3.2,.3,.4),pel=lambda t:1.6-1.9*hop(t),scale=af,floor=F,speed=round(V,3),flow=.9)
    S=62.; Q=[.3,2.3,4.3,6.3]; c2=lambda t:sum(.17*sst(p+.15,p+.95,t) for p in Q); V2=.68/8; st=lambda t:sum(win(t,p+.1,p+.95,.12,.2) for p in Q); al=lambda t:c2(t)-V2*t-.03; sn,cs=np.sin(np.radians(S)),np.cos(np.radians(S))
    cl=go(s,'Climb',8.,'遡上（幼魚のころ）','ぬれた岩や堰の壁を、吸盤で張り付いては体をくねらせて少しずつ登る。','ヨシノボリ類が吸盤で滝や堰を越える記載。登り方の細部は推定',[],40,pi=-S,y=lambda t:al(t)*sn,z=lambda t:al(t)*cs,bend=wave(lambda t:4.2*st(t)+.2,3.,.55,.13),spread=lambda t:.95-.35*st(t)+.25*st(t)*np.sin(T2*3*t),scull=lambda t:.1+.35*st(t),erect=.05,pel=lambda t:1.9-1.2*st(t),scale=af,floor=F,slope=S,speed=round(V2,3))
    R=[1.0,1.5,3.1,3.6,4.9]; n=lambda t:sum(win(t,p,p+.22,.06,.1) for p in R); pk=[(0,-2),(.6,6),(.95,15),(1.8,14),(2.3,0),(2.9,4),(3.1,15),(3.9,14),(4.4,2),(4.9,15),(5.3,12),(5.8,-2),(6,-2)]
    fo=go(s,'Forage',6.,'藻はみ・虫とり','石の表面に口をつけ、付着藻類や小さな虫をついばんでは、少し移る。','食性は近縁のヨシノボリ類の記載から推定',[Kick(2.35,.5,1,.06,.24,0),Kick(4.25,.5,-1,.06,.24,0)],50,pi=pk,ya=[(0,0),(2.3,0),(2.6,-12),(4.2,-12),(4.5,6),(5.4,6),(5.9,0),(6,0)],y=lambda t:np.maximum(0,F+.006+low(keyed(t,pk)))+.012*n(t)*0,z=lambda t:.018*n(t)+.05*(sst(2.35,2.7,t)-sst(5.0,5.9,t)),spread=.75,scull=.15,erect=.3,pel=1.2,gape=lambda t:15*n(t)*(.5-.5*np.cos(T2*5*t)),scale=af,floor=F)
    u=lambda t:win(t,.8,6.4,.5,.6); q=lambda t:win(t,1.6,2.5,.12,.15)+win(t,3.6,4.6,.12,.15); hp=[2.7,4.8]; h2=lambda t:sum(win(t,p+.03,p+.28,.05,.12) for p in hp)
    co=go(s,'Court',8.,'求愛','雄が流れの中で全てのひれを張り、体を震わせては小さく跳ね、雌を石の下の巣へ誘う。','近縁種の野外研究（雄が誇示して巣へ導く）。姿勢は推定',[Kick(2.65,.5,1,.08,.2,0,down=.1),Kick(4.75,.5,-1,.08,.2,0,down=.1),Kick(6.7,.5,1,.05,.3,0)],60,pi=lambda t:-3-5*u(t),ya=lambda t:keyed(t,[(0,0),(1,-14),(2.7,-14),(3.0,18),(4.8,18),(5.1,-8),(6.4,-8),(7.4,0),(8,0)]),y=lambda t:.018*u(t)+.045*h2(t),z=[(0,0),(2.7,0),(3.05,.16),(4.8,.16),(5.15,.30),(6.4,.30),(7.8,0),(8,0)],bend=add2(wave(lambda t:2.4*q(t),8.,.35,.15),curl(lambda t:3*u(t)*np.sin(T2*t/4))),spread=lambda t:.7+.45*u(t)-1.*h2(t),scull=.12,erect=lambda t:.2+1.15*u(t),pel=lambda t:1.5-1.2*h2(t),gape=lambda t:5*q(t),scale=af,floor=F,flow=.6)
    f3=lambda t:win(t,.8,3.4,.4,.5)+win(t,5.6,7.2,.4,.5); k3=lambda t:win(t,4.1,4.9,.3,.35)
    ne=go(s,'Nest',8.,'卵の世話','雄が石の下にとどまり、天井に産み付けられた卵に、胸びれと尾で新しい水を送る。','ヨシノボリ属の記載（石の下の巣で雄が卵を守る、あおぐ）。速さは推定',[],50,pi=lambda t:-4-8*k3(t),y=lambda t:.050*k3(t),bend=wave(lambda t:.4+2.6*f3(t),2.,-.1,.17),spread=.55,scull=lambda t:.15+1.0*f3(t),fs=3.,erect=lambda t:-.25+.1*k3(t),pel=1.5,gape=lambda t:8*k3(t)*(.5-.5*np.cos(T2*3*t)),scale=af,floor=F,stone=.215)
    s.escape('逃避','C字に曲げて反転し、底すれすれを走って石の陰へ向かう。',CS,s1=.022,s2=.028,ang=92,T=.095,go=.6,floor0=True,floor=F); return [ho,mv,cl,fo,co,ne,s.clips[-1]]
def gillf(g,A,B=None):
    B=B or .62*A; return {'Operculum_L':(0,lambda t:-A*g(t),0),'Operculum_R':(0,lambda t:A*g(t),0),'GillMembrane_L':(0,lambda t:-B*g(t),0),'GillMembrane_R':(0,lambda t:B*g(t),0)},{'GillMembrane_'+q:(1,lambda t:1+.16*g(t),lambda t:1+.26*g(t)) for q in 'LR'}
def betta(m,s,b,T,dv,lbl):
    long=lbl[0]; g=lambda t:win(t,1.2,3.6,.18,.45)+.92*win(t,4.7,6.3,.18,.5); u=lambda t:win(t,.8,6.8,.4,.7); G,Sc=gillf(g,58.)
    fl=go(s,'Flare',8.,'威嚇（えらぶた張り）','えらぶたを開いて暗い膜を張り、すべてのひれを広げて相手に向き合う。','本種の行動研究（侵入者への最初の誇示）。開く角度と間合いは推定',[],50,pi=lambda t:-5*u(t)+2*np.sin(T2*t/4),ya=lambda t:9*np.sin(T2*t/4)*u(t),ro=lambda t:3*np.sin(T2*t/4+1)*u(t),z=lambda t:.10*u(t)+.02*np.sin(T2*t/2)*u(t),y=lambda t:.012*np.sin(T2*t/4),bend=add2(curl(lambda t:3.4*np.sin(T2*t/4+.6)*u(t)),wave(lambda t:1.5+1.*u(t),1.,.3,.2)),spread=.12,scull=1.1,erect=lambda t:.1+1.1*u(t),pel=lambda t:.3+1.2*u(t),gape=lambda t:4*g(t),fins=G,scale=Sc)
    c=B(m,'chosen',{'Display':('Display','側面の誇示','体の横を見せて並び、ひれを広げ、尾を大きく打って水を送る。','本種の行動目録（側面誇示と尾打ち）。尾打ちの速さは推定'),'AirBreath':('AirBreath','空気呼吸','水面へ上がり、口先で空気を吸って戻る。','本種は水面で空気を吸わないと生きられない。動きは近縁種の記載から推定'),'Nest':('Nest','泡巣づくり','雄が水面で空気を含み、粘液で包んだ泡を吐いて巣にする。','本種の繁殖の記載。姿勢と速さは推定')},1.0 if long else .94)
    n,D,t,r,tr,ex,sc=c['Display']; h=win(t,1.0*D/6,2.0*D/6,.15,.4)
    for q,k in((1,'L'),(-1,'R')): r['Operculum_'+k]=(0*t,-q*48*h,0*t); r['GillMembrane_'+k]=(0*t,-q*30*h,0*t); sc['GillMembrane_'+k]=(1+0*t,1+.14*h,1+.24*h)
    k=[Kick(.3,1.,1,.070,T,dv,8,up=.08,down=.16),Kick(1.7,.5,-1,.066,T,dv*.6,-11,up=.08,down=.16),Kick(2.9,1.,1,.070,T,dv,7,up=.08,down=.16),Kick(4.3,.5,-1,.066,T,dv*.6,-9,up=.08,down=.16),Kick(5.2,.5,1,.06,T,dv*.4,5,up=.08,down=.16)]
    s.cruise(6.,k,'泳ぎ',lbl[1],lbl[2],pec=.8,pecfs=2.,late=.4); cr=s.clips[-1]
    s.hover(6.,[Kick(2.0,.5,1,.026,.55,.03,10,down=.2),Kick(4.4,.5,-1,.026,.55,.03,-10,down=.2)],'定位',lbl[3],'胸びれとひれの動きは推定',erect=.30,pitch=-6.); ho=s.clips[-1]
    s.escape('逃避',lbl[4],lbl[5],s1=.026 if long else .022,s2=.034 if long else .028,T=.13 if long else .10,A=.10 if long else .115,go=.40 if long else .58); return [fl,c['Display'],cr,ho,c['AirBreath'],c['Nest'],s.clips[-1]]
_sl='C字に曲げて反転する。長いひれが抵抗になり、加速は鈍い。'; _se='ひれが大きすぎると跳ぶ力が落ちるという本種の実験から、加速を弱めた'
bveil=lambda m,s,b:betta(m,s,b,.62,.20,(1,'尾をゆっくり打ち、垂れた長い尾びれを波打たせて進む。','推定。長いひれを考えて打つ速さを遅くした','胸びれを交互にあおぎ、長いひれを垂らして漂う。',_sl,_se))
bhalf=lambda m,s,b:betta(m,s,b,.66,.18,(1,'半円形の尾を半ば畳み、扇のようにゆっくり振って進む。','推定。大きなひれを考えて打つ速さを遅くした','胸びれを交互にあおぎ、大きなひれを畳み気味に漂う。',_sl,_se))
bcrown=lambda m,s,b:betta(m,s,b,.56,.21,(1,'櫛のように分かれた鰭条の先を、しならせながら進む。','推定','胸びれを交互にあおぎ、とがった鰭条を揺らして漂う。',_sl,_se))
bplak=lambda m,s,b:betta(m,s,b,.42,.34,(0,'短い尾をきびきび打って進む。','推定。野生型に近い短いひれを考えて速くした','胸びれを交互にあおぎ、短いひれで姿勢を保つ。','C字に曲げて反転し、尾を連打して素早く離れる。','ひれが小さいほうが跳ぶ力が高いという本種の実験から、長いひれの3タイプより速くした'))
def badis(m,s,b):
    F=round(fy(m,b)-.10,3); top=float((430.-m.f.PT.min())*KK)
    s.hover(6.,[Kick(1.8,.5,1,.026,.4,.03,12,down=.18),Kick(4.3,.5,-1,.026,.4,.03,-12,down=.18)],'定位','底のすぐ上で、胸びれを交互に動かして浮く。','胸びれの交互の打ち方は本種の実測（毎秒2.5〜4.1回）',erect=.55,pitch=1.,floor=F); ho=s.clips[-1]
    PK=[2.5,5.4]; Z=[(0,0),(.4,0),(2.2,.10),(2.42,.10),(2.52,.24),(3.0,.20),(3.6,.18),(5.1,.26),(5.32,.26),(5.42,.38),(6.0,.30),(7.8,0),(8,0)]; G=lambda t:22*sum(pulse(t,p,.045,.07)+.35*pulse(t,p+.2,.04,.08) for p in PK); st=lambda t:sum(win(t,p-1.6,p-.1,.4,.08) for p in PK)
    fo=go(s,'Forage',8.,'忍び寄って捕食','ゆっくり近づいて止まり、小さな甲殻類や虫を一瞬で吸い込む。','動きが遅い小動物食という近縁種の記載。忍び寄り方は推定',[Kick(2.38,.5,1,.06,.2,0),Kick(5.28,.5,-1,.06,.2,0)],60,pi=[(0,2),(1.0,6),(2.4,13),(2.6,10),(3.4,3),(4.6,-4),(5.3,-9),(5.6,-7),(6.6,2),(8,2)],ya=[(0,0),(.8,6),(2.6,6),(3.6,-10),(5.6,-10),(7.2,0),(8,0)],z=Z,y=lambda t:.03*win(t,4.6,5.9,.6,.7),spread=lambda t:.15+.6*sum(win(t,p+.1,p+.5,.08,.3) for p in PK),scull=lambda t:.95-.35*st(t),fs=3.,erect=lambda t:.35+.35*st(t),pel=lambda t:.35+.3*st(t),gape=G,floor=F)
    ks=[Kick(.3,1.,1,.066,.42,.30,10,up=.06,down=.14),Kick(1.7,.5,-1,.062,.42,.18,-16,up=.06,down=.14),Kick(2.9,1.,1,.066,.42,.30,12,up=.06,down=.14),Kick(4.4,.5,-1,.062,.42,.18,-6,up=.06,down=.14)]; s.cruise(6.,ks,'見回り','巣穴を出て、短く泳いでは止まり、あたりを巡る。','本種の記載（巣穴を出る行動は多くが30秒〜1分）。泳ぎは推定',pec=.8,pecfs=3.,late=.8,floor=F); cr=s.clips[-1]
    cf=[2.0,2.28,2.56]; ro=lambda t:win(t,1.75,2.85,.35,.45); F2=round(fy(m,b)-.10,3)
    ch=go(s,'Chafe',6.,'体をこする','体を横に倒し、底に脇腹をすばやくこすりつける。','本種の記載（巡回中によく見られ、1回で最大11回）。速さは推定',[Kick(1.7,3.,1,.075,.24,0,up=.06,down=.15)],60,ro=lambda t:58*ro(t),pi=lambda t:10*ro(t),ya=[(0,0),(1.6,0),(2.9,24),(4.4,24),(5.6,0),(6,0)],y=lambda t:-.045*ro(t)-.018*sum(pulse(t,p,.09,.12) for p in cf),z=[(0,-.05),(1.5,-.05),(3.0,.18),(4.2,.18),(5.8,-.05),(6,-.05)],spread=lambda t:.2-.9*ro(t),scull=lambda t:.8*(1-ro(t)),fs=3.,erect=lambda t:.45-.4*ro(t),pel=lambda t:.4-.4*ro(t),floor=F2,puff=cf)
    y1=lambda t:win(t,1.6,2.5,.6,.5)
    ya_=go(s,'Yawn',5.,'あくび','口を大きく開け、背びれと尻びれを立てる。','本種の記載（あくびの定義）。速さは推定',[],50,pi=lambda t:-9*y1(t),bend=curl(lambda t:-1.6*y1(t)),spread=lambda t:.15+.5*y1(t),scull=lambda t:.85-.3*y1(t),fs=3.,erect=lambda t:.4+.85*y1(t),pel=lambda t:.35+.9*y1(t),gape=lambda t:27*y1(t),floor=F)
    F3=round(fy(m,b)-.05,3); f3=lambda t:win(t,.8,3.6,.4,.4)+win(t,4.8,7.0,.4,.5)
    fa=go(s,'Fan',8.,'卵の世話','雄が巣穴にとどまり、胸びれをあおいで卵に新しい水を送る。ときどき体を細かく震わせる。','本種の記載（雄だけが世話をする、あおぎは定位に似た動き、震えも行う）',[],50,pi=lambda t:-4+0*t,ya=lambda t:5*np.sin(T2*t/8),bend=wave(lambda t:.8+1.3*f3(t)+2.*win(t,3.9,4.5,.1,.15)*1.,3.,-.05,.16),spread=.35,scull=lambda t:.5+.95*f3(t),fs=3.5,erect=-.1,pel=.8,floor=F3,eggs='floor',stone=round(top+.075,3))
    s.escape('逃避','C字に曲げて反転し、巣穴のほうへ走る。',CS,s1=.024,s2=.030,T=.11,go=.5,floor0=True,floor=F); return [ho,fo,cr,ch,ya_,fa,s.clips[-1]]
K=dict(bveil=bveil,bhalf=bhalf,bcrown=bcrown,bplak=bplak,badis=badis,rummy=rummy,bphan=bphan,cardi=cardi,gneon=gneon,hetero=hetero,espei=espei,pgud=pgud,oto=oto,aji=aji,aina=aina,kujime=kujime,mejina=mejina,ito=ito,hao=hao,kusa=kusa,monte=monte,ranchu=ranchu,ruri=ruri)
_b0=dict(lo=.24,a=.28,b=.80,fs=2.,br=(1.,2.2),stroke=26,tau=.6)
P0=dict(bveil=_b0,bhalf=_b0,bcrown=_b0,bplak=dict(_b0,tau=.75),badis=dict(lo=.22,a=.3,b=.82,fs=3.,br=(1.,2.4),stroke=24,dsc=.5,dsw=.5,tau=.7),monte=dict(fs=3.,dsc=.55,stroke=17),ranchu=dict(lo=.16,a=.42,b=.92,fs=2.,br=(1.,3.),stroke=24,tau=.6),pgud=dict(fs=2.,br=(2.,2.4),stroke=22,dsc=.6),oto=dict(lo=.14,a=.38,b=.85,fold=38,spread=14,fs=2.,br=(1.,1.),stroke=11,dsc=.8,tau=.45),bphan=dict(fs=3.,dsw=.5))
def build(m,k=None):
    k=k or m.f.key; s=tet(m,**P0.get(k,{})); return K[k](m,s,float(m.f.PB.max()))
