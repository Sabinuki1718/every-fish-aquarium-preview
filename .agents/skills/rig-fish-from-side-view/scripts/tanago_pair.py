"""二枚貝に産卵するタナゴ類のペアの動き。種ごとの寸法・根拠は species の pair=dict(...) で渡す（references/tanago-pair.md）。
単位は全長=1、秒。二枚貝の出水管を原点の真下 (0,YS,0) に置く"""
from motlib import *
from fg import K
F=-.66; YS=-.44                                   # 底の高さ / 貝の水管の高さ
def place(m,p,pitch,dy=0.,dz=0.):
    """体の点 p(3D) が水管の真上 dy に来るときの (y,z) 移動量"""
    r=np.asarray(m.bp[0]); v=np.asarray(p)-r; a=np.radians(pitch); y=v[1]*np.cos(a)-v[2]*np.sin(a); z=v[1]*np.sin(a)+v[2]*np.cos(a); return YS+dy-r[1]-y,dz-r[2]-z
def pt(m,x,y): return m.W3(0,m.f.Y(y),m.f.X(x))
def quiver(A,f=8.): return wave(A,f,.35,.13)       # 小さく速い震え
def start(m): s=tet(m,fs=m.f.c['pair'].get('fs',4.5),br=(1.,1.6),stroke=24,tau=.7,sync=1,dsc=.5); return s

RHOD='近縁種（ヨーロッパタナゴ属 Rhodeus）の行動記載から推定'
SWIM='タナゴ類の体形と魚類一般の間欠遊泳から推定'
def setup(m):
    P=dict(m.f.c['pair']); B=dict(look=RHOD,watch=RHOD,cruise=SWIM,territory=RHOD,escort=RHOD,attend=RHOD,court=RHOD,inspect=RHOD,milt=RHOD,spawn=RHOD,forage=SWIM); B.update(P.get('basis',{})); P['B']=B; P['len']=0.
    if m.f.c.get('ovi'): q=np.array(m.f.c['ovi']['pts'],float); P['len']=np.linalg.norm(np.diff(q,axis=0),axis=1).sum()/(m.f.c['xr'][1]-m.f.c['xr'][0])
    s=start(m); return s,P,B
def kicker(P):                                      # 大きい種ほど尾の1拍を長くする
    q=P.get('beat',1.)
    return lambda t,n,d,a,T,*r:Kick(t,n,d,a,T*q,*r)
def male(m):
    s,P,B=setup(m); nose=pt(m,*P['nose']); vent=pt(m,*P['vent']); Kick=kicker(P)
    s.hover(8.,[Kick(1.6,.5,1,.035,.45,.03,4),Kick(5.2,.5,-1,.035,.45,.03,-4)],'底を見て止まる','頭を約30度下げて底の近くに止まる。背鰭はたたみ、胸鰭を左右同時にあおぐ。',B['look'],pitch=28,erect=-.1,drift=.7,floor=F); s.clips[-1][4][:,1]-=.29
    u=lambda t:win(t,.8,8.6,.8,.9)
    go(s,'Watch',10.,'鰭を張って見張る','頭を深く下げ、背鰭と臀鰭を広げたまま、体の向きをゆっくり変える。',B['watch'],[Kick(1.6,.5,1,.045,.5,0),Kick(4.4,.5,-1,.045,.5,0),Kick(7.4,.5,1,.045,.5,0)],50,
       pi=lambda t:28+30*u(t)+2*np.sin(T2*t/5),ya=[(0,0),(.8,0),(2.6,58),(3.6,50),(6.4,-55),(7.4,-48),(9.4,0),(10,0)],y=lambda t:-.29+.15*u(t),bend=add2(wave(lambda t:1.6+0*t,.5,.2,.2)),spread=.15,scull=1.,erect=lambda t:-.1+1.1*u(t),pel=lambda t:.4+.5*u(t),floor=F)
    s.cruise(4.,[Kick(.3,1.,1,.07,.30,.40,4),Kick(2.2,1.,-1,.07,.30,.40,-4)],'泳ぐ','尾を1〜2回打っては惰性で進む。',B['cruise'],pec=.35)
    on=lambda t:win(t,.7,5.2,.35,.6)
    go(s,'Territory',8.,'縄張り','背鰭と臀鰭を立てて側面を見せ、近づく相手へ短く突進して戻る。',B['territory'],[Kick(2.5,2.,1,.10,.17,0),Kick(4.6,.5,-1,.06,.26,0),Kick(5.4,.5,1,.05,.28,0)],50,
       pi=[(0,0),(.8,-5),(2.3,-5),(2.6,2),(3.6,0),(8,0)],ya=[(0,0),(.4,0),(1.2,42),(2.2,42),(2.55,0),(3.3,0),(4.3,-30),(5.6,-14),(6.8,0),(8,0)],z=[(0,0),(2.45,0),(2.95,.52),(3.3,.55),(6.6,0),(8,0)],x=[(0,0),(2.6,0),(4.6,-.06),(6.6,0),(8,0)],
       bend=add2(quiver(lambda t:1.5*win(t,1.1,2.2,.2,.2),7.),curl(lambda t:-2.6*win(t,1.,2.2,.35,.2))),spread=lambda t:.35*on(t)-1.1*win(t,2.5,3.0,.06,.2)+.5*win(t,3.15,3.7,.12,.4),scull=lambda t:.8-.6*win(t,2.45,3.0,.08,.2),erect=lambda t:.45+.75*on(t),pel=lambda t:.4+.7*on(t),floor=F)
    fy_=place(m,pt(m,*P.get('nose_f',P['nose'])),27,.08)[1]                                               # 雌の鼻先が貝の上に来る前後位置
    go(s,'Escort',10.,'寄り添い','後ろから雌の腹側へ滑り込んで並び、前へ抜けて上がり、向きを変えて後ろへ戻る。',B['escort'],[Kick(.15,1.,1,.05,.36,0),Kick(2.7,1.5,-1,.075,.30,0),Kick(4.5,.5,1,.08,.34,0),Kick(5.2,1.5,-1,.06,.32,0),Kick(7.3,.5,1,.08,.34,0),Kick(8.4,1.,-1,.055,.34,0)],60,
       z=[(0,fy_-.85),(1.5,fy_-.06),(2.6,fy_+.04),(3.7,fy_+.42),(4.6,fy_+.46),(6.9,fy_-1.15),(7.9,fy_-1.15),(10,fy_-.85)],x=[(0,-.30),(1.3,-.235),(2.6,-.235),(3.6,-.40),(4.9,-.78),(6.8,-.80),(8.0,-.42),(9.4,-.30),(10,-.30)],y=[(0,-.24),(1.3,-.35),(2.5,-.35),(3.6,.02),(6.4,.02),(8.6,-.20),(10,-.24)],
       ya=[(0,0),(2.6,0),(3.4,-14),(4.0,-14),(5.1,-180),(6.6,-180),(7.8,-352),(8.6,-360),(10,-360)],pi=[(0,20),(1.3,8),(2.5,8),(3.0,-12),(3.8,14),(5.,2),(7.4,14),(10,20)],
       spread=lambda t:.1-.45*win(t,.35,1.0,.2,.4)-.6*win(t,2.7,3.4,.1,.3),scull=lambda t:.85-.5*win(t,2.7,3.4,.1,.3),erect=lambda t:-.1+1.05*win(t,3.1,4.4,.35,.6),pel=.4,floor=F,mussel=True,pair='Attend')
    q=lambda t:win(t,1.0,2.8,.25,.3)+.8*win(t,3.9,4.8,.25,.3)+win(t,6.2,8.0,.3,.4); y1,z1=place(m,nose,38,.07); X=-.36
    go(s,'Court',10.,'求愛・誘導','雌の横で体を小刻みに震わせ、先に貝の真上へ泳いで場所を示し、雌に譲ってまた震える。',B['court'],[Kick(.3,.5,1,.05,.3,0),Kick(2.9,1.,-1,.07,.28,0),Kick(4.9,1.,1,.06,.30,0)],80,
       pi=[(0,0),(.9,-3),(2.7,-3),(3.8,38),(4.8,38),(5.8,-6),(6.6,0),(10,0)],ya=[(0,0),(1.,16),(2.6,16),(3.6,0),(4.8,0),(5.8,-8),(6.6,14),(8.2,14),(9.4,0),(10,0)],x=[(0,X),(2.7,X),(3.8,0),(4.8,0),(5.9,X),(10,X)],y=[(0,0),(2.7,0),(3.8,y1),(4.8,y1),(6.0,0),(10,0)],z=[(0,0),(2.7,0),(3.8,z1),(4.8,z1),(6.2,0),(10,0)],
       bend=quiver(lambda t:3.2*q(t)),spread=lambda t:.2+.15*q(t),scull=lambda t:.8-.3*q(t),erect=lambda t:.5+.6*q(t),pel=lambda t:.4+.5*q(t),floor=F,mussel=True,pair='Inspect')
    y2,z2=place(m,vent,9,.10,-.10); y3,z3=place(m,vent,9,.10,.12); g=lambda t:win(t,5.65,6.8,.2,.25)
    go(s,'Milt',10.,'放精','雌の産卵を横で待ち、直後に貝の上をかすめて体を震わせる。',B['milt'],[Kick(4.95,1.,1,.07,.26,0),Kick(6.9,1.,-1,.07,.28,0)],80,
       pi=[(0,0),(2.,14),(4.8,14),(5.65,9),(6.7,9),(7.6,-8),(9.6,0),(10,0)],ya=[(0,0),(1.6,14),(4.5,14),(5.5,0),(6.8,0),(7.6,-8),(9.2,0),(10,0)],x=[(0,X),(4.8,X),(5.6,0),(6.8,0),(8.2,X),(10,X)],y=[(0,0),(1.8,-.03),(4.8,-.03),(5.65,y2),(6.8,y3),(8.6,0),(10,0)],z=[(0,0),(1.8,-.08),(4.8,-.08),(5.65,z2),(6.8,z3),(9.4,0),(10,0)],
       bend=quiver(lambda t:1.4*win(t,2.6,4.6,.3,.3)+4.2*g(t),9.),spread=lambda t:.25-.55*g(t),scull=lambda t:.85-.6*g(t),erect=lambda t:.6+.55*win(t,2.,6.9,.4,.4),pel=lambda t:.5+.3*g(t),floor=F,mussel=True,pair='Spawn')
    s.escape('逃げる','体をC字に曲げてから反転し、一気に離れる。',CS,floor=F)
    return s.clips
def female(m):
    s,P,B=setup(m); nose=pt(m,*P['nose']); base=pt(m,*P['vent']); Kick=kicker(P); hg=P.get('hang',1.); dip=P.get('dip',.47*P['len']); R1,R2,R3=P.get('ovi_rot',(44,22,24))
    def ov(n,D,a=5.,f=.5):                          # 産卵管は引きずられて遅れて揺れる
        c=s.clips[-1]; t,r=c[2],c[3]; w=T2*round(f*D)/D; r['Ovipositor1']=(a*.6*np.sin(w*t),0*t,a*np.sin(w*t-.6)); r['Ovipositor2']=(a*.7*np.sin(w*t-.9),0*t,a*np.sin(w*t-1.6)); r['Ovipositor3']=(a*.9*np.sin(w*t-1.8),0*t,a*1.3*np.sin(w*t-2.5))
    def hang(p):                                    # 頭を下げた分だけ、産卵管が重みで下へ垂れる
        r=s.clips[-1][3]
        for n,q in(('Ovipositor1',.55),('Ovipositor2',.45),('Ovipositor3',.35)): e=r[n]; r[n]=(e[0]-p*q*hg,e[1],e[2])
    s.hover(8.,[Kick(1.9,.5,-1,.032,.45,.03,-4),Kick(5.6,.5,1,.032,.45,.03,4)],'底を見て止まる','頭を約30度下げて底の近くに止まる。産卵管はゆるく垂れてしなる。',B['look'],pitch=28,erect=-.1,drift=.7,floor=F); s.clips[-1][4][:,1]-=.27; ov('Hover',8.,11.,.5); hang(28)
    s.cruise(4.,[Kick(.5,1.,-1,.065,.32,.36,-4),Kick(2.4,1.,1,.065,.32,.36,4)],'泳ぐ','尾を1〜2回打っては惰性で進み、産卵管が後ろへなびく。',B['cruise'],pec=.35); c=s.clips[-1]; t=c[2]; c[3]['Ovipositor1']=(14+3*np.sin(T2*t/2),0*t,5*np.sin(T2*t/2-.8)); c[3]['Ovipositor2']=(4+3*np.sin(T2*t/2-.8),0*t,5*np.sin(T2*t/2-1.6)); c[3]['Ovipositor3']=(3+4*np.sin(T2*t/2-1.6),0*t,7*np.sin(T2*t/2-2.4))
    snap(s,[1.7,3.6],'採餌',P.get('food','底の近くで小さく突いて食べ、少し下がる。'),B['forage'],gap=13,lg=.07,floor=F,down=P.get('down',24)); ov('Forage',6.)
    ya_,za_=place(m,nose,27,.08); n_=lambda t:win(t,5.6,7.4,.8,.8)
    go(s,'Attend',10.,'貝のそばで待つ','頭を下げて貝のそばにとどまり、ときどき口先を寄せる。雄が腹側へ入っても、その場を動かない。',B['attend'],[Kick(2.8,.5,1,.035,.42,0),Kick(6.0,.5,-1,.03,.42,0)],50,
       pi=lambda t:27+7*n_(t)+1.5*np.sin(T2*t/5),y=lambda t:ya_+.02*n_(t)+.008*np.sin(T2*t/5),z=lambda t:za_+.03*n_(t)+.008*np.sin(T2*t/10),bend=wave(lambda t:1.2+0*t,.5,.2,.2),spread=.12,scull=.9,erect=-.05,pel=.35,floor=F,mussel=True,pair='Escort'); ov('Attend',10.,12.,.5); hang(27)
    y1,z1=place(m,nose,46,.06); u=lambda t:win(t,6.0,8.0,.5,.5)
    go(s,'Inspect',10.,'貝をのぞく','雄について行き、頭を下げて出水管に口先を寄せ、水の様子を確かめる。',B['inspect'],[Kick(2.9,.5,-1,.05,.34,0),Kick(4.9,1.,1,.06,.32,0),Kick(8.3,1.,-1,.06,.32,0)],50,
       pi=lambda t:keyed(t,[(0,0),(2.8,0),(3.8,12),(4.8,12),(6.1,46),(8.0,46),(9.1,-5),(10,0)])+3*np.sin(T2*1.*t)*u(t),y=[(0,0),(4.6,0),(6.1,y1),(8.0,y1),(9.7,0),(10,0)],x=[(0,.0),(2.6,0),(3.7,.34),(4.8,.34),(6.0,0),(10,0)],z=lambda t:keyed(t,[(0,0),(2.6,0),(3.7,-.12),(4.6,-.12),(6.1,z1),(8.0,z1),(9.7,0),(10,0)])+.010*np.sin(T2*1.*t+1)*u(t),bend=wave(lambda t:1.8*u(t),1.,.3,.2),spread=lambda t:.15+.2*u(t),scull=lambda t:.8+.25*u(t),erect=lambda t:.45-.25*u(t),pel=lambda t:.35+.2*u(t),floor=F,mussel=True,pair='Court'); ov('Inspect',10.,6.)
    y0,z0=place(m,nose,44,.07); y2,z2=place(m,base,13,dip); w=lambda t:win(t,3.7,4.7,.25,.25); v=lambda t:win(t,3.55,4.85,.35,.45)
    go(s,'Spawn',10.,'産卵','貝をのぞいたあと前へ出て、産卵管を出水管に差し込み、体を震わせて卵を産み、すばやく離れる。',B['spawn'],[Kick(.6,1.,1,.06,.32,0),Kick(2.95,1.,-1,.06,.24,0),Kick(4.95,1.5,1,.085,.22,0),Kick(7.4,.5,-1,.05,.3,0)],80,
       pi=[(0,0),(.6,0),(1.8,44),(2.8,44),(3.6,13),(4.8,13),(5.5,-16),(7.2,0),(10,0)],y=[(0,0),(.4,0),(1.8,y0),(2.8,y0),(3.6,y2),(4.8,y2),(6.0,.02),(10,0)],z=[(0,0),(.4,0),(1.8,z0),(2.8,z0),(3.6,z2),(4.8,z2),(6.0,.62),(7.4,.62),(9.6,0),(10,0)],x=[(0,0),(4.8,0),(5.9,.36),(8.0,.36),(9.8,0),(10,0)],
       bend=quiver(lambda t:2.6*w(t),9.),spread=lambda t:.2+.35*v(t),scull=lambda t:.85-.4*v(t),erect=lambda t:.45-.3*v(t),pel=lambda t:.4+P.get('pel_spawn',.5)*v(t),fins={'Ovipositor1':(lambda t:-R1*v(t)+4*np.sin(T2*.5*t)*(1-v(t)),0,lambda t:4*np.sin(T2*.5*t-.6)*(1-v(t))),'Ovipositor2':(lambda t:-R2*v(t)+4*np.sin(T2*.5*t-1)*(1-v(t)),0,lambda t:5*np.sin(T2*.5*t-1.6)*(1-v(t))),'Ovipositor3':(lambda t:-R3*v(t)+5*np.sin(T2*.5*t-1.8)*(1-v(t)),0,lambda t:6*np.sin(T2*.5*t-2.4)*(1-v(t)))},floor=F,mussel=True,pair='Milt')
    s.escape('逃げる','体をC字に曲げてから反転し、一気に離れる。',CS,floor=F); ov('Escape',4.,7.)
    return s.clips
def build(m): return (female if m.f.c['pair']['sex']=='f' else male)(m)
