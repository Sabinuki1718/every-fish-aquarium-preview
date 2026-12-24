"""種ごとのモーション。長さの単位は全長(1.0)、時間は秒。
 体のしなり: Ashraf ほか2020 の式 y=f(t)·包絡線·sin2π(s−t/T)。頭と胴前部の振れは硬さに応じて抑える(推定)"""
import os
import numpy as np
from fg import sst,K
T2=2*np.pi
grid=lambda D,f:np.linspace(0,D,int(round(D*f))+1)
def keyed(t,pts):
    pts=sorted(pts); out=np.full(len(t),pts[0][1],float)
    for (a,u),(b,v) in zip(pts,pts[1:]): m=(t>=a)&(t<=b); out[m]=u+(v-u)*sst(a,b,t[m])
    out[t>pts[-1][0]]=pts[-1][1]; return out
pulse=lambda t,c,u,d:sst(c-u,c,t)*(1-sst(c,c+d,t)); win=lambda t,a,b,u=.1,d=.1:sst(a-u,a,t)*(1-sst(b,b+d,t)); breath=lambda t,f,a,p=0:a*(.5-.5*np.cos(T2*f*t+p))
class Kick:
    def __init__(k,t,beats=.5,side=1,A=.09,T=.20,dv=.5,yaw=0.,up=.03,down=.065): k.__dict__.update(locals()); k.dur=beats*T
    def f(k,t): x=t-k.t; return sst(0,k.up,x)*(1-sst(k.dur,k.dur+k.down,x))
class Mo:
    P=dict(lo=.30,a=.22,b=.72,fold=22,spread=38,fs=4.,jaw0=0.,br=(2.,2.6),dsc=.72,tau=.8,stroke=19,dsw=1.)
    def __init__(s,m,**k):
        s.m=m; s.p={**s.P,**k,**m.f.c.get('mop',{})}; s.p['jaw0']=m.f.c.get('jaw0',s.p['jaw0']); f=m.f; X0,TT=f.X0,m.tt; s.L=(TT-X0)*K; s.N=np.array([X0,m.jt[0],*m.SP,*m.tl,TT]); s.sn=(s.N-X0)/(TT-X0); s.clips=[]
        s.sw=None
        if 'Sword1' in m.ID: s.sw=(np.array([s.bx('Sword1'),s.bx('Sword2'),1175.])-X0)/(TT-X0)
        s.dsn=(m.SP[0]-X0)*K                                                     # 骨の原点→吻端
    def bx(s,n): return s.m.bn[s.m.ID[n]][2]
    def env(s,q): return (q+.03125)/1.03125*(s.p['lo']+(1-s.p['lo'])*sst(s.p['a'],s.p['b'],q))
    def wave(s,t,kicks,D,q):
        y=np.zeros((len(t),len(q)))
        for k in kicks:
            for o in(-D,0,D): tt=t-o; y+=k.f(tt)[:,None]*k.A*s.env(q)[None]*np.sin(T2*(q[None]-(tt[:,None]-k.t)/k.T)+(np.pi if k.side>0 else 0))
        return y
    def pack(s,t,kicks,D,surge=1.,extra=None):
        y=s.wave(t,kicks,D,s.sn); a=-np.degrees(np.arctan(np.diff(y,axis=1)/np.diff(s.sn))); o=0*t; b={'Root':a[:,2],'Head':a[:,0]-a[:,2]}
        for i in range(1,8): b[f'Spine{i}']=a[:,2+i]-a[:,1+i]
        for i in range(1,4): b[f'Tail{i}']=a[:,9+i]-a[:,8+i]
        if s.sw is not None: yy=s.wave(t-.02,kicks,D,np.r_[s.sn[11],np.minimum(s.sw,1.35)]); c=-np.degrees(np.arctan(np.diff(yy,axis=1)/np.diff(np.r_[s.sn[11],s.sw])))*.8; b['Sword1']=c[:,1]-a[:,10]; b['Sword2']=c[:,2]-c[:,1]
        for n,e in(extra or {}).items(): b[n]=b.get(n,o)+e
        r={n:(o,v,o) for n,v in b.items()}; tt,v,z=s.speed(kicks,D); tr=np.stack([y[:,2]*s.L,o,surge*np.interp(t%D,tt,z,period=D)],-1); s.v=v; return r,tr,y
    def speed(s,kicks,D,n=3000):
        tt=np.arange(n)*D/n; dt=D/n; acc=np.zeros(n)
        for k in kicks: w=k.dur+.5*k.down; acc[((tt-k.t)%D)<w]+=k.dv/w
        v=np.zeros(n); v0=0.
        for _ in range(8):
            for i in range(n): v0+=dt*(acc[i]-v0/s.p['tau']); v[i]=v0
        z=np.cumsum(v-v.mean())*dt; return tt,v,z-z.mean()
    def heading(s,t,kicks,D,w=.12):
        g=lambda q:sum((k.yaw*sst(k.t-.01,k.t+w,q) for k in kicks),0*q); assert abs(sum(k.yaw for k in kicks))<1e-6; return g(t)-g(np.linspace(0,D,1500)).mean()
    @staticmethod
    def add(r,n,ax=0,ay=0,az=0): a=r.get(n,(0,0,0)); r[n]=(a[0]+ax,a[1]+ay,a[2]+az)
    def fins(s,r,t,spread,scull=0.,fs=None,erect=1.,pel=0.,sc=None,sync=False,drop=0.):
        p=s.p; o=0*t; spread,scull,erect,pel=[o+v for v in(spread,scull,erect,pel)]; fs=fs or p['fs']; q=p['stroke']
        for g,n in((1,'L'),(-1,'R')):
            h=T2*fs*t+(0 if g>0 or sync or p.get('sync') else np.pi*.92); base=np.where(spread<0,-spread*p['fold'],-spread*p['spread'])
            r['PectoralFin_'+n]=(scull*q*.58*np.sin(h-1.35)+np.maximum(spread,0)*6+drop,g*(base-scull*q*np.sin(h)),g*scull*q*.37*np.sin(h-.6)); r['PectoralFin2_'+n]=(o,g*(-scull*q*.63*np.sin(h-1.05)+np.maximum(spread,0)*9),o); r['PelvicFin_'+n]=(o,o,g*(-7+13*pel+1.5*scull*np.sin(h)))
        e=np.clip(erect,-1.1,1.4); s.sc={}
        for n in('DorsalFin','DorsalFin2','AnalFin'):
            if n in s.m.ID and not(n=='AnalFin' and s.sw is not None): d=p['dsc'] if n!='AnalFin' else (p['dsc']+1)/2; s.sc[n]=(o+1,d+(1-d)*e,o+1)
        cf=p.get('cfold',.90); s.sc['Tail2']=(o+1,cf+(1-cf)*np.clip(e,-1.1,1.12),o+1)
    def follow(s,r,y):
        o=0*y[:,0]; w=s.p['dsw']
        for n,c,i,l in(('DorsalFin',-190,5,9),('DorsalFin2',-150,6,8),('AnalFin',150,7,10),('AdiposeFin',-90,8,8)):
            if n in s.m.ID: r[n]=(o,o,np.clip(c*w*y[:,i],-l,l))
    def flow(s,D,t,r):
        """長いひれの先を、尾の動きに遅れてなびかせる"""
        T=[b[0] for b in s.m.bn if 'Tip' in b[0]]
        if not T: return
        A=sum((np.broadcast_to(np.asarray(r[k][1],float),t.shape) for k in['Root']+[f'Spine{i}' for i in range(1,8)]+['Tail1'] if k in r),0*t); Y=np.unwrap(np.radians(A)); Y=np.degrees(Y-(Y[-1]-Y[0])*t/D); L=lambda d:np.interp((t-d)%D,t,Y); g=s.p.get('flow',1.); n=max(1,round(D*.55))
        for i,k in enumerate(T):
            d=(L(.06)-L(.20)); d2=L(.10)-L(.30); rp=s.p.get('ripple',5.)*np.sin(T2*n*t/D-i*1.1)+s.p.get('ripple',5.)*.5*np.sin(T2*(2*n+1)*t/D-i*2.); c=lambda v,m:m*np.tanh(v/m)
            if k[0]=='C': r[k]=(0*t,c(-g*d2*.8,38)+rp,0*t)
            else: q=1 if k[0]=='A' else -1; r[k]=(0*t,c(-g*d*.55,26)+.6*rp,q*(c(-g*d*.6,28)+rp))
    def out(s,n,D,t,r,tr,label,note,basis,**ex):
        s.flow(D,t,r)
        if 'Operculum_L' in s.m.ID and 'Operculum_L' not in r:                          # ふだんの呼吸: えらぶたがわずかに開閉する
            h=breath(t,s.p['br'][0],3.2,-1.2)
            for q,k in((1,'L'),(-1,'R')): r['Operculum_'+k]=(0*t,-q*h,0*t); r['GillMembrane_'+k]=(0*t,-q*h*.6,0*t)
        g=max(max(abs(np.broadcast_to(np.asarray(v,float),t.shape)[0]-np.broadcast_to(np.asarray(v,float),t.shape)[-1])%360 for v in e) for e in r.values()); g=min(g,360-g); assert g<.6 and np.abs(tr[0]-tr[-1]).max()<.004,(n,g,np.abs(tr[0]-tr[-1]).max())
        s.clips.append((n,D,t,r,tr,{'label':label,'note':note,'basis':basis,'duration':D,**ex},s.sc))
    jaw=lambda s,t,op=0.,b=1.:(s.p['jaw0']+breath(t,s.p['br'][0],s.p['br'][1])*b+op,0*t,0*t)
    # ------- 共通の型 -------
    def cruise(s,D,kicks,label,note,basis,fps=50,pec=0.,pecfs=None,late=.5,roll=2.2,**ex):
        t=grid(D,fps); r,tr,y=s.pack(t,kicks,D); s.add(r,'Root',ay=s.heading(t,kicks,D),ax=1.4*np.sin(T2*t/D),az=sum(-roll*k.side*pulse(t,k.t+.08,.08,.25) for k in kicks)); b=np.clip(sum(k.f(t-o) for k in kicks for o in(-D,0,D)),0,1); g=np.convolve(np.tile(1-b,3),np.hanning(int(fps*.3)|1)/np.hanning(int(fps*.3)|1).sum(),'same')[len(t):2*len(t)]; g[-1]=g[0]
        s.fins(r,t,-1+(late+pec*.9)*g,scull=pec*g+.10*g,fs=pecfs,erect=.25+.45*g,pel=.12*g); s.follow(r,y); r['Jaw']=s.jaw(t); tr[:,1]+=.010*np.sin(T2*t/D-.8); s.out('Cruise',D,t,r,tr,label,note,basis,speed=round(float(s.v.mean()),3),kicks=[k.t for k in kicks],**ex)
    def hover(s,D,kicks,label,note,basis,fps=40,scull=1.,pitch=0.,drift=1.,erect=.95,spread=.12,**ex):
        t=grid(D,fps); r,tr,y=s.pack(t,kicks,D,surge=.8); w=T2*t/D; fs=s.p['fs']; s.add(r,'Root',ay=s.heading(t,kicks,D,.25),ax=pitch+1.6*np.sin(w+.4)+.4*np.sin(fs*T2*t),az=1.5*np.sin(w*2)); s.fins(r,t,spread+.08*np.sin(w),scull=scull*(1-.35*sum((pulse(t,k.t+.08,.12,.4) for k in kicks),0*t)+.10*np.sin(w*2+.7)),erect=erect+.05*np.sin(w),pel=.35+.15*np.sin(w*2)); s.follow(r,y); r['Jaw']=s.jaw(t,b=1.25)
        tr+=drift*np.stack([.006*np.sin(w*2+1),.014*np.sin(w)+.0015*np.sin(fs*T2*t+.6),.010*np.sin(w+2)],-1); s.out('Hover',D,t,r,tr,label,note,basis,**ex)
    def escape(s,label,note,basis,s1=.025,s2=.030,ang=100,yaw=38,beats=2.5,T=.085,A=.12,go=.6,D=4.,E=.6,floor0=False,**ex):
        e1,e2=E+s1,E+s1+s2; t=np.unique(np.round(np.r_[grid(D,30),np.arange(E-.02,E+.75,1/180)],5)); c1=sst(E,e1,t)*(1-sst(e1+.002,e2+.003,t)); c2=sst(e1+.004,e2,t)*(1-sst(e2+.002,e2+s2*1.4,t)); w=np.array([13,15,15,14,12,10,8,7,7,6.])*ang/107; nm=[f'Spine{i}' for i in range(1,8)]+['Tail1','Tail2','Tail3']; x={n:-a*c1+a*(.40 if n[0]=='T' else .62)*c2 for n,a in zip(nm,w)}; x['Head']=9*c1-3*c2
        if s.sw is not None: x['Sword1']=14*c1-20*c2; x['Sword2']=12*c1-16*c2
        kk=[Kick(e2,beats,-1,A,T,up=.02,down=.12),Kick(2.35,.5,-1,.06,max(.2,T*2)),Kick(2.95,.5,-1,.065,max(.2,T*2))]; r,tr,y=s.pack(t,kk,D,surge=0,extra=x); y2=yaw*.55; Y=yaw*sst(E,e1+.003,t)+y2*sst(e1+.005,e2+.02,t)-(yaw+y2)*.52*sst(2.34,2.54,t)-(yaw+y2)*.48*sst(2.94,3.14,t); s.add(r,'Root',ay=Y); te=e2+beats*T
        g=go*sst(E+.02,te+.10,t)+go*.1*sst(te+.1,te+.9,t)-go*1.1*sst(te+.6,D-.1,t); a=np.radians(np.minimum(Y,yaw+y2)); tr[:,2]+=g*np.cos(a); tr[:,0]+=g*np.sin(a); tr[:,1]+=(.10 if floor0 else -.05)*(sst(E,E+.3,t)-sst(1.6,3.7,t)); dash=sst(E-.01,E+.01,t)*(1-sst(te+.15,te+.28,t)); brake=sst(te+.18,te+.34,t)*(1-sst(1.8,2.3,t)); calm=1-np.clip(sst(E-.02,E,t)*(1-sst(1.7,2.4,t)),0,1)
        s.fins(r,t,.12*calm-dash+brake,scull=calm*.9,fs=round(s.p['fs']*D)/D,erect=.9*(1-.85*dash),pel=.35*calm-.4*dash+brake); s.follow(r,y); s.add(r,'Root',ax=(-7 if floor0 else 7)*sst(E,E+.08,t)*(1-sst(.95,1.4,t)),az=-14*sst(E,E+.03,t)*(1-sst(E+.05,1.0,t))); r['Jaw']=s.jaw(t); s.out('Escape',D,t,r,tr,label,note,basis,slow=True,**ex)

def fy(m,y): return -(y-430.)*K                                                    # 画像yの高さ(原点からの全長比)
def build(m):
    """motions_<key>.py → motlib の見本 → 6種の型 の順に探す"""
    own=f'motions_{m.f.key}.py'
    if os.path.exists(own): import importlib; return importlib.import_module(own[:-3]).build(m)
    k=m.f.c.get('motion',m.f.key)
    if k=='tanago_pair': import tanago_pair; return tanago_pair.build(m)
    import motlib
    return motlib.build(m,k) if k in motlib.K else base(m,k)
def base(m,k):
    f=m.f; belly=float(f.PB.max())
    assert k in('sword','cory','inpa','chosen','kisu','kij'),f'{f.key}: motions_{f.key}.py を書くか、species の motion= に既存の型を指定する'
    if k=='sword':
        s=Mo(m,fs=3.,jaw0=-2.,dsc=.62,stroke=17); T=.26
        s.cruise(5.,[Kick(.15,.5,1,.075,T,.36,5),Kick(.80,1.,-1,.085,T,.52,-6),Kick(1.60,.5,1,.072,T,.34,6),Kick(2.25,.5,-1,.075,T,.36,-5),Kick(2.90,1.5,1,.085,T,.66,5),Kick(3.80,.5,-1,.072,T,.34,-6),Kick(4.40,.5,1,.07,T,.33,1)],'巡航','尾を打って滑る。剣は尾びれに遅れてしなる。','間欠遊泳は小型魚の一般則から推定')
        s.hover(6.,[Kick(1.5,.5,1,.03,.3,.06,8,down=.14),Kick(3.6,.5,-1,.028,.3,.05,-13,down=.14),Kick(5.2,.5,1,.028,.3,.05,5,down=.14)],'定位','胸びれであおいで留まる。背びれは半分ほど寝かせる。','胸びれの動きは推定',erect=.35)
        D=9.; t=grid(D,40); q=[Kick(.2,.5,1,.05,.28,0),Kick(7.0,.5,-1,.06,.28,0),Kick(7.9,.5,1,.05,.28,0)]; u=win(t,1.6,3.4,.6,.5); qv=win(t,1.7,3.3,.2,.2)*np.sin(T2*8*t)+.5*win(t,4.2,6.0,.2,.2)*np.sin(T2*8*t); bk=win(t,4.0,6.2,.4,.5); w=np.array([5,7,9,10,11,11,10,9,7,5.]); nm=[f'Spine{i}' for i in range(1,8)]+['Tail1','Tail2','Tail3']; x={n:-a*u-3.2*bk*np.sin(i*.75)+qv*(.3+.22*i) for i,(n,a) in enumerate(zip(nm,w))}; x['Head']=6*u; x['Sword1']=-9*u+3*qv; x['Sword2']=-9*u+4*qv
        r,tr,y=s.pack(t,q,D,surge=0,extra=x); s.add(r,'Root',ay=42*u+14*bk,az=-9*u-4*bk,ax=-5*bk); tr[:,2]+=keyed(t,[(0,0),(1.2,.10),(3.8,.12),(6.3,-.42),(6.9,-.42),(8.7,0),(9,0)]); tr[:,0]+=.10*u; s.fins(r,t,.35*u+.55*bk,scull=.55+.55*bk,erect=.35+.95*win(t,.8,6.4,.5,.6),pel=.5*u,sync=False); s.follow(r,y); s.add(r,'AnalFin',ax=-20*pulse(t,6.4,.12,.25)); r['Jaw']=s.jaw(t); s.out('Court',D,t,r,tr,'求愛','背びれを立て、体と剣をU字に曲げて震わせ、後ろ向きに泳いで雌へ寄る。','本種で記載された求愛行動')
        D=6.; t=grid(D,40); pk=[1.1,2.6,4.2]; q=[Kick(p-.16,.5,(-1)**i,.05,.26,0) for i,p in enumerate(pk)]; r,tr,y=s.pack(t,q,D,surge=0); pi=keyed(t,[(0,6),(.9,26),(1.9,24),(2.3,14),(2.6,28),(3.5,25),(3.8,12),(4.2,27),(5.1,22),(5.6,8),(6,6)]); s.add(r,'Root',ax=pi,ay=keyed(t,[(0,0),(2.2,0),(2.6,-14),(3.8,-14),(4.2,8),(5.2,8),(5.8,0),(6,0)])); go=sum(.055*win(t,p,p+.75,.16,.4) for p in pk); a=np.radians(pi); tr[:,2]+=go*np.cos(a); tr[:,1]-=go*np.sin(a); nib=sum(win(t,p,p+.7,.05,.1) for p in pk); s.fins(r,t,.15+.3*nib,scull=.9,erect=.3,pel=.4); s.follow(r,y); r['Jaw']=(s.p['jaw0']+breath(t,2,2)+11*nib*(.5-.5*np.cos(T2*4*t)),0*t,0*t); s.out('Forage',D,t,r,tr,'ついばみ','頭を下げ、水草や石の表面を続けてかじり取る。','食性の一般情報から推定')
        s.escape('逃避','体をC字に曲げて反転し、尾を連打する。','本種の逃避実験（最大速度まで0.010〜0.019秒）に合わせた',s1=.017,s2=.022,T=.08,go=.5)
    if k=='cory':
        s=Mo(m,lo=.14,a=.38,b=.85,fold=38,spread=14,fs=3.,br=(2.,2.0),stroke=11,dsc=.86,tau=.45); F=round(fy(m,belly)-24*K,4); nm=[f'Spine{i}' for i in range(1,8)]
        def barb(r,t,a,p=0.): 
            for g,n in((1,'L'),(-1,'R')): r['Barbel_'+n]=(-10+a*np.sin(T2*3*t+p+g*.7),g*a*.8*np.sin(T2*2*t+g),g*(8+a*.5*np.sin(T2*3*t+1.1*g)))
        D=8.; t=grid(D,25); q=[Kick(3.6,.5,1,.03,.24,0,down=.12)]; r,tr,y=s.pack(t,q,D,surge=0); w=T2*t/D; s.add(r,'Root',ax=1.2+.5*np.sin(w),ay=keyed(t,[(0,0),(3.55,0),(3.8,9),(6.2,9),(6.6,0),(8,0)])); s.fins(r,t,.6,scull=.18*win(t,3.4,4.0,.2,.3),erect=.35+.5*win(t,3.4,4.6,.2,.6),pel=2.0); s.follow(r,y); barb(r,t,3.5); r['Jaw']=s.jaw(t); tr[:,2]+=.03*(sst(3.6,3.9,t)-sst(6.2,6.7,t)); s.out('Rest',D,t,r,tr,'着底','腹びれと胸びれの棘で体を支えて休む。ひげは動き続ける。','底生生活は本種の情報、細部は推定',floor=F)
        D=6.; t=grid(D,40); q=[Kick(.9,.5,1,.045,.2,0),Kick(2.3,1.,-1,.05,.2,0),Kick(4.0,.5,1,.045,.2,0)]; r,tr,y=s.pack(t,q,D,surge=0); dg=keyed(t,[(0,9),(.6,12),(1.4,14),(2.2,10),(2.8,14.5),(3.8,12),(4.3,14),(5.4,10),(6,9)]); s.add(r,'Root',ax=dg+1.1*np.sin(T2*3*t),ay=keyed(t,[(0,-6),(.9,-6),(1.2,8),(2.3,8),(2.6,-10),(4,-10),(4.4,5),(5.4,-6),(6,-6)])+1.6*np.sin(T2*1.5*t),az=1.5*np.sin(T2*t)); tr[:,1]+=s.dsn*np.sin(np.radians(dg))-.052; tr[:,2]+=keyed(t,[(0,-.10),(.9,-.08),(1.3,-.02),(2.3,0),(2.8,.08),(4,.09),(4.4,.02),(6,-.10)]); s.fins(r,t,.7,scull=.6,erect=.6,pel=1.2+.5*np.sin(T2*1.5*t)); s.follow(r,y); barb(r,t,11.); r['Jaw']=(5*(.5-.5*np.cos(T2*4*t)),0*t,0*t); s.out('Forage',D,t,r,tr,'底あさり','吻を砂につけ、ひげで探りながら食べ物をふるい分ける。','本種の一般的な記載',floor=F,puff=[1.4,2.9,4.4])
        s.cruise(5.,[Kick(.2,1.5,1,.085,.17,.75,7),Kick(1.1,1.,-1,.08,.17,.6,-9),Kick(2.0,2.,1,.088,.17,.95,6),Kick(3.2,1.,-1,.08,.17,.6,-8),Kick(4.1,1.,1,.078,.17,.55,4)],'泳ぎ','短く数回尾を打っては止まる、底近くのせわしない泳ぎ。','体が骨板で硬い点と観察情報から推定',fps=60,late=.9,floor=F-.10)
        D=9.; H=2.0; t=np.unique(np.round(np.r_[grid(D,30),np.arange(.9,3.9,1/60)],5)); q=[Kick(1.15,7.,1,.085,.115,0,up=.05,down=.08),Kick(2.35,3.,-1,.07,.14,0,down=.12)]; r,tr,y=s.pack(t,q,D,surge=0); pi=keyed(t,[(0,1.5),(.9,0),(1.28,-76),(2.0,-72),(2.09,-20),(2.24,56),(2.95,48),(3.4,4),(3.7,1.5),(9,1.5)]); s.add(r,'Root',ax=pi,az=keyed(t,[(0,0),(1.9,0),(2.12,24),(2.6,10),(3.2,0),(9,0)]),ay=keyed(t,[(0,0),(2.0,0),(2.4,20),(3.6,20),(5.6,20),(6.2,0),(9,0)]))
        up=lambda t:H*np.interp(t,[0,1.02,1.12,1.30,1.98,2.02,2.10,2.4,3.0,3.55,9],[0,0,.02,.13,.985,1.,.975,.72,.22,0,0]); q3=np.linspace(-.05,.05,21); tr[:,1]+=np.mean([up(t+d) for d in q3],0); my=tr[:,1]-s.dsn*np.sin(np.radians(pi)); top=float(t[my.argmax()]); lv=np.sort(np.interp(np.arange(1.7,2.4,.001),t,my))[-66]; tr[:,2]+=.10*sst(1.0,1.4,t)+.42*sst(2.0,3.4,t)-.52*sst(5.4,7.6,t)*1.; q2=win(t,1.05,3.3,.15,.3); s.fins(r,t,.6-1.5*q2,erect=.35,pel=2.0-2.*q2,scull=.4*win(t,5.4,7.5,.3,.3)); s.follow(r,y); barb(r,t,3.5); r['Jaw']=(breath(t,2,2)+20*win(t,top-.03,top+.035,.03,.04),0*t,0*t); s.out('AirGulp',D,t,r,tr,'空気呼吸','底から水面へ突進し、一瞬で空気を飲んで潜る。出るのは肛門からの泡。','近縁のC. aeneusの実測（口を出す時間0.06〜0.07秒）',floor=F,surface=round(float(lv),4),tall=1,bubble=[[2.28,'vent']])
        s.escape('逃避','C字に曲がって跳ね、底すれすれを走る。','魚類一般のCスタートから推定',s1=.022,s2=.027,ang=80,T=.09,go=.6,floor0=True,floor=F-.02)
    if k=='inpa':
        s=Mo(m,jaw0=-2.)
        s.cruise(4.,[Kick(.10,.5,1,.085,.2,.55,6),Kick(.55,.5,-1,.080,.2,.52,-6),Kick(1.15,1.,1,.096,.2,.80,5),Kick(1.75,.5,-1,.085,.2,.55,-6),Kick(2.20,.5,1,.078,.2,.50,4),Kick(2.75,1.,-1,.096,.2,.80,-7),Kick(3.35,.5,1,.085,.2,.55,4)],'巡航','ひと打ちしては滑る、小型カラシンの間欠遊泳。','近縁の小型テトラの実測値',fps=60)
        s.hover(6.,[Kick(1.45,.5,1,.034,.26,.09,8,down=.14),Kick(3.4,.5,-1,.03,.26,.08,-12,down=.14),Kick(5.0,.5,1,.03,.26,.08,4,down=.14)],'定位','中層で胸びれをあおぎ、群れの中で間合いを保つ。','中層で群れる習性は本種、動きは推定')
        D=6.; t=grid(D,40); w=T2*t/D; R=.40; q=[Kick(.5+i*1.0,.5,(-1)**i,.045,.3,0,down=.15) for i in range(6)]; qv=sum(win(t,c,c+.55,.1,.1) for c in(1.6,4.6))*np.sin(T2*9*t); x={f'Spine{i}':-2.6+qv*(.2+.25*i) for i in range(1,8)}; x['Tail1']=2.*qv; x['Tail2']=2.2*qv; r,tr,y=s.pack(t,q,D,surge=0,extra=x); s.add(r,'Root',ay=np.degrees(w),az=-12+3*np.sin(w*3),ax=-5+3*np.sin(w*2)); tr+=np.stack([-R*np.cos(w),.02*np.sin(w*3),R*np.sin(w)],-1); s.fins(r,t,-.1,scull=.7,erect=1.3,pel=1.2); s.follow(r,y); r['Jaw']=s.jaw(t); s.out('Spar',D,t,r,tr,'雄の誇示','雄どうしが並んで回り、ひれを張って体を震わせる。','雄の誇示は本種の飼育記載、回り方は推定',partner='orbit')
        D=6.; PK=[1.30,2.75,4.55]; t=grid(D,50); q=[Kick(p-.13,.5,g,.068,.2,0,yw) for p,g,yw in zip(PK,(1,-1,1),(5,-11,6))]; r,tr,y=s.pack(t,q,D,surge=0); s.add(r,'Root',ay=s.heading(t,q,D)); pi=keyed(t,[(0,-2),(1.0,-14),(1.36,-16),(1.9,0),(2.5,12),(2.82,14),(3.4,0),(4.3,-10),(4.6,-12),(5.3,-2),(6,-2)]); lg=sum(a*sst(p-.12,p+.02,t)*(1-sst(p+.06,p+.8,t)) for p,a in zip(PK,(.12,.10,.13))); a=np.radians(pi); tr[:,2]+=lg*np.cos(a); tr[:,1]-=lg*np.sin(a); s.add(r,'Root',ax=pi); nr=sum(sst(p-.16,p-.1,t)*(1-sst(p,p+.05,t)) for p in PK); bk=sum(sst(p+.03,p+.16,t)*(1-sst(p+.45,p+.75,t)) for p in PK); s.fins(r,t,.1+.8*bk-nr,scull=1-.8*nr-.4*bk,erect=.9-.5*nr,pel=.35+.5*bk); s.follow(r,y); r['Jaw']=(s.p['jaw0']+breath(t,2,2.6)+17*sum(pulse(t,p-.005,.045,.05)+.4*pulse(t,p+.16,.04,.07) for p in PK),0*t,0*t); s.out('Forage',D,t,r,tr,'摂餌','中層を漂う小さな獲物へ短く突いて食べる。','本種の飼育・生態記載から推定')
        s.escape('逃避','C字に曲げて反転し、連打で離れる。','魚類一般のCスタートから推定',s1=.022,s2=.028)
    if k=='chosen':
        s=Mo(m,lo=.24,a=.28,b=.80,fs=2.,jaw0=-3.,br=(1.,2.4),dsc=.50,stroke=24,dsw=.45,tau=.7); T=.44
        s.cruise(6.,[Kick(.3,.5,1,.075,T,.22,7,down=.14),Kick(1.5,1.,-1,.08,T,.30,-9,down=.14),Kick(2.9,.5,1,.07,T,.20,6,down=.14),Kick(4.0,.5,-1,.075,T,.22,-8,down=.14),Kick(5.0,.5,1,.07,T,.20,4,down=.14)],'泳ぎ','胸びれでこぎながら、ときどき尾をゆっくり打って進む。','止水性の生態から推定',pec=.75)
        s.hover(6.,[Kick(2.0,.5,1,.026,.5,.03,9,down=.2),Kick(4.4,.5,-1,.026,.5,.03,-9,down=.2)],'定位','水草の間で胸びれを交互に動かし、やや頭を上げて漂う。','胸びれの動きは推定',erect=.35,pitch=-5.)
        D=9.; H=.95; t=grid(D,40); q=[Kick(1.2,1.5,1,.05,.5,0,down=.2),Kick(4.05,.5,-1,.05,.4,0,down=.15)]; r,tr,y=s.pack(t,q,D,surge=0); pi=keyed(t,[(0,-4),(.9,-10),(1.8,-38),(3.3,-42),(3.65,-30),(4.3,18),(5.6,10),(6.6,-4),(9,-4)]); s.add(r,'Root',ax=pi,ay=keyed(t,[(0,0),(3.7,0),(4.4,34),(7.0,34),(8.4,0),(9,0)]),az=3*np.sin(T2*t/3)); tr[:,1]+=H*sst(.9,3.35,t)-H*sst(3.75,6.6,t); tr[:,2]+=.14*sst(1.0,3.2,t)-.14*sst(6.2,8.6,t); s.fins(r,t,.1,scull=1.,erect=.35+.4*win(t,3.3,4.2,.2,.4),pel=.4); s.follow(r,y); my=tr[:,1]-s.dsn*np.sin(np.radians(pi)); g=float(t[my.argmax()]); lv=np.sort(np.interp(np.arange(2.,5.,.001),t,my))[-260]; r['Jaw']=(s.p['jaw0']+breath(t,1,2.4)+19*win(t,g-.04,g+.10,.07,.08),0*t,0*t); s.out('AirBreath',D,t,r,tr,'空気呼吸','ゆっくり水面へ上がり、口先で空気を吸って戻る。古い空気は泡で出る。','同属のM. opercularisの記載（約1分に1回）',surface=round(float(lv),4),bubble=[[3.95,'gill']],mid=1)
        D=6.; t=grid(D,50); tb=[2.0,2.9,3.8]; x={}; S=win(t,.7,5.0,.5,.6); qv=win(t,.9,1.7,.2,.2)*np.sin(T2*6*t)+win(t,4.4,5.0,.1,.2)*np.sin(T2*6*t); bt=sum(np.where((t>c)&(t<c+.8),np.sin(np.clip((t-c)/.8,0,1)*T2)*np.sin(np.clip((t-c)/.8,0,1)*np.pi),0) for c in tb)
        for i in range(1,8): x[f'Spine{i}']=S*3.8*np.sin((i-1)/6*T2*.8+.3)+qv*(.3+.25*i)+bt*(2.+1.6*i)
        x['Tail1']=bt*13+2*qv; x['Tail2']=bt*13+2.4*qv; x['Tail3']=bt*12; x['Head']=-3*bt; r,tr,y=s.pack(t,[],D,surge=0,extra=x); s.add(r,'Root',az=-10*S,ax=-6*S,ay=-4*bt); tr[:,0]+=.03*S; s.fins(r,t,.2*S,scull=.6,erect=.35+.95*S,pel=.4+1.1*S); s.follow(r,y); r['Jaw']=(s.p['jaw0']+breath(t,1,2.4)+4*S,0*t,0*t); s.out('Display',D,t,r,tr,'誇示','ひれを全開にして横向きに並び、体を震わせ、低い頻度で尾を大きく打つ。','同属の行動目録（側面誇示・尾打ち）',partner='lateral')
        D=8.; t=grid(D,40); up=.95; r,tr,y=s.pack(t,[Kick(5.2,2.5,1,.07,.5,0,up=.2,down=.3)],D,surge=0); n=win(t,.5,4.3,.4,.5); pi=keyed(t,[(0,-22),(.6,-38),(4.3,-38),(5.0,-6),(6.8,-6),(7.6,-22),(8,-22)]); s.add(r,'Root',ax=pi,ay=keyed(t,[(0,0),(4.6,0),(5.2,22),(6.2,-20),(7.2,0),(8,0)])); tr[:,1]+=up-.07+.07*n-.16*win(t,5.0,6.8,.5,.6); tr[:,2]+=.03*np.sin(T2*t/4)*n; s.fins(r,t,.1,scull=1.,erect=.5+.75*win(t,4.8,6.9,.4,.5),pel=.5); s.follow(r,y); r['Jaw']=(s.p['jaw0']+breath(t,1,2)*(1-n)+13*n*(.5-.5*np.cos(T2*2*t)),0*t,0*t); s.out('Nest',D,t,r,tr,'泡巣','雄が水面で泡を吐いて巣をつくり、巣の下で体を振る。','本種の繁殖記載',surface=round(up+s.dsn*np.sin(np.radians(38))+.012,3),nest=1,mid=1,foam=round(float(m.bp[0][2]+s.dsn*np.cos(np.radians(38))),3))
        s.escape('逃避','C字に曲げて反転し、水草の陰へ走る。','魚類一般のCスタートから推定',s1=.025,s2=.032,T=.11,go=.5)
    if k=='kisu':
        s=Mo(m,lo=.34,a=.15,b=.68,fs=2.,jaw0=-4.,br=(1.,2.4),dsc=.55,stroke=16,tau=1.0); T=.36; H=.45; F=-H
        s.cruise(5.,[Kick(.2,1.,1,.072,T,.62,5),Kick(1.2,1.5,-1,.078,T,.85,-6),Kick(2.5,1.,1,.072,T,.62,6),Kick(3.5,1.5,-1,.078,T,.85,-7),Kick(4.6,.5,1,.06,T,.30,2)],'巡航','砂底の少し上を、尾を打っては滑って移動する。','底から約10cm上を群れで泳ぐ観察に合わせた',floor=F)
        s.hover(6.,[Kick(1.8,.5,1,.024,.42,.05,6,down=.2),Kick(4.2,.5,-1,.024,.42,.05,-6,down=.2)],'定位','砂底近くで背びれを立て、静かに留まる。','推定',floor=F,erect=.8)
        D=7.; t=grid(D,50); PK=[1.7,2.7,4.1]; q=[Kick(.5,1.,1,.05,T,0),Kick(5.2,1.,-1,.05,T,0)]; r,tr,y=s.pack(t,q,D,surge=0); pi=keyed(t,[(0,2),(.5,6),(1.4,38),(2.0,40),(2.4,34),(2.7,40),(3.2,36),(3.7,32),(4.1,40),(4.7,34),(5.4,-10),(6.3,2),(7,2)]); s.add(r,'Root',ax=pi,ay=keyed(t,[(0,0),(2.1,0),(2.6,-12),(3.4,-12),(3.9,8),(4.8,8),(5.8,0),(7,0)])); dn=sst(.5,1.5,t)*(1-sst(4.8,6.2,t)); st=sum(.030*pulse(t,p,.10,.35) for p in PK); tr[:,1]+=dn*(F+s.dsn*np.sin(np.radians(pi))-.004+.015)-st*.8; tr[:,2]+=.12*dn+st*.6; op=sum(win(t,p,p+.12,.06,.09)+.45*win(t,p+.38,p+.5,.06,.1) for p in PK); s.fins(r,t,.15+.25*dn,scull=.9,erect=.5,pel=.5+.4*dn); s.follow(r,y); r['Jaw']=(s.p['jaw0']+breath(t,1,2.2)+15*op,0*t,0*t); s.out('Forage',D,t,r,tr,'砂底の摂餌','口を下へ突き出して砂ごと吸い込み、砂はえらから出す。','本種の観察記載。口の伸びは表現していない',floor=F,puff=PK,gill=[p+.45 for p in PK])
        D=9.; t=np.unique(np.round(np.r_[grid(D,30),np.arange(.6,2.6,1/80)],5)); q=[Kick(.62,1.,1,.085,.2,0,down=.05),Kick(.98,8.,-1,.075,.13,0,up=.05,down=.25),Kick(5.9,5.,1,.06,.16,0,up=.1,down=.2)]; r,tr,y=s.pack(t,q,D,surge=0); pi=keyed(t,[(0,0),(.55,0),(.85,46),(1.25,42),(2.1,-3.5),(5.7,-3.5),(6.4,-22),(7.2,-6),(8,0),(9,0)]); s.add(r,'Root',ax=pi); half=float((f.PB-f.PT).max()/2*K); sink=F-half*.95; tr[:,1]+=keyed(t,[(0,0),(.58,0),(1.02,F+s.dsn*.70+.02),(2.15,sink),(5.75,sink),(7.4,0),(9,0)]); tr[:,2]+=keyed(t,[(0,0),(.58,0),(1.02,.18),(2.15,.42),(5.75,.42),(7.2,.62),(7.6,.60),(8.9,0),(9,0)]); b=win(t,1.0,6.0,.3,.4); s.fins(r,t,.12*(1-b)-1.*b,scull=.9*(1-b),erect=.8*(1-b)-1.05*b,pel=.35*(1-b)-.4*b); s.follow(r,y); r['Jaw']=s.jaw(t,b=1-.4*b); s.out('Burrow',D,t,r,tr,'潜砂','驚くと頭から砂に突っ込み、体をくねらせて埋まる。しばらくして出てくる。','砂に潜る習性は本種、潜り方の細部は推定',floor=F,puff=[1.05,1.3,1.6,1.9,6.0,6.3],big=1)
        s.escape('逃避','C字に曲げて反転し、一気に離れる。','魚類一般のCスタートから推定',s1=.032,s2=.042,ang=92,T=.13,go=.6,floor=F)
    if k=='kij':
        s=Mo(m,lo=.24,a=.25,b=.78,fs=1.,jaw0=-8.,br=(.5,3.6),dsc=.55,stroke=24,dsw=.45,tau=1.3); T=.80; F=round(fy(m,belly)-46*K,4)
        D=8.; t=grid(D,25); r,tr,y=s.pack(t,[],D,surge=0); w=T2*t/D; s.add(r,'Root',ax=-3.5+.5*np.sin(w),ay=keyed(t,[(0,0),(3,0),(4.2,4),(6.4,4),(7.6,0),(8,0)]),az=-3+.6*np.sin(w)); x=3*np.sin(w); 
        for i in(5,6,7): s.add(r,f'Spine{i}',ay=3+x*.4)
        s.fins(r,t,.75,scull=.30,fs=.5,erect=.18+.2*win(t,3,4.4,.4,.8),pel=1.6); s.follow(r,y); r['Jaw']=s.jaw(t); s.out('Rest',D,t,r,tr,'着底','昼は岩陰で、腹びれを支えに体を止め、ゆっくり呼吸する。','昼は物陰に潜む習性は本種、姿勢は推定',floor=F)
        s.hover(8.,[Kick(3.0,.5,1,.02,.9,.02,7,down=.3),Kick(6.0,.5,-1,.02,.9,.02,-7,down=.3)],'定位','丸い胸びれを交互に大きくあおいで、岩のそばに浮く。','胸びれの動きは推定',erect=.35,drift=.7)
        s.cruise(8.,[Kick(.3,1.5,1,.07,T,.42,4,up=.12,down=.25),Kick(2.6,1.,-1,.068,T,.30,-7,up=.12,down=.25),Kick(4.5,1.5,1,.07,T,.42,6,up=.12,down=.25),Kick(6.6,.5,-1,.06,T,.20,-3,up=.12,down=.25)],'巡航','薄明や夜、ゆっくり尾を打って獲物を探し歩くように泳ぐ。','夜行性は本種の実験、泳ぎの数値は推定',fps=40,pec=.35,roll=1.2)
        D=7.; t=np.unique(np.round(np.r_[grid(D,30),np.arange(2.3,3.2,1/160)],5)); X=2.62; pre=sst(1.9,2.45,t)*(1-sst(X-.02,X+.06,t)); rel=sst(X-.02,X+.06,t)*(1-sst(X+.08,X+.32,t)); x={f'Spine{i}':(9*np.sin((i-1)/6*T2)*pre-8*np.sin((i-1)/6*T2*.7+.4)*rel) for i in range(1,8)}; x['Tail1']=-12*pre+13*rel; x['Tail2']=-11*pre+14*rel; x['Tail3']=-8*pre+12*rel; r,tr,y=s.pack(t,[Kick(X+.05,1.,-1,.07,.22,0,down=.2),Kick(5.2,.5,1,.04,.9,0,up=.15,down=.3)],D,surge=0,extra=x); s.add(r,'Root',ax=2-5*rel); tr[:,2]+=.20*sst(.2,2.3,t)-.03*pre+.36*sst(X-.01,X+.11,t)+.05*sst(X+.1,X+.5,t)-.61*sst(3.4,6.8,t); gp=sst(X+.005,X+.062,t)*(1-sst(X+.085,X+.23,t)); ch=win(t,3.1,4.4,.1,.3)*(.5-.5*np.cos(T2*2.*(t-3.1))); dash=win(t,X-.02,X+.2,.05,.2); s.fins(r,t,.1-1.*dash+.9*win(t,X+.35,X+1.0,.12,.5),scull=(1-pre*.6)*(1-dash),erect=.3+.95*win(t,2.1,3.0,.4,.8),pel=.3+.7*win(t,X+.35,X+1.,.1,.4)); s.follow(r,y); r['Jaw']=(s.p['jaw0']+breath(t,.5,3)*np.clip(1-win(t,2.0,3.2,.3,.3),0,1)*(1-0)+34*gp+7*ch,0*t,0*t); a,b=r['Jaw'][0][0],r['Jaw'][0][-1]; r['Jaw']=(r['Jaw'][0]-(b-a)*t/D,0*t,0*t); s.out('Ambush',D,t,r,tr,'待ち伏せ捕食','そっと近づき、体をためて飛び出し、大口で吸い込む。スローが見やすい。','待ち伏せ型は本種の情報、口の速さは他魚の吸い込み実測（50〜100ミリ秒）',slow=True)
        s.escape('逃避','C字に曲げて反転し、岩陰へ逃げ込む。','魚類一般のCスタートから推定',s1=.042,s2=.055,ang=88,T=.18,beats=2.,A=.11,go=.5)
    return s.clips
