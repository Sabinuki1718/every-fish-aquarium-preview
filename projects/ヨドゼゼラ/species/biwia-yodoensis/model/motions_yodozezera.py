"""ヨドゼゼラの動き。根拠の区分は research_yodozezera.md と同じ（本種／近縁種／推定）"""
from motlib import *
from motlib import floor_of
def _yodo(m, male=False):
    s=Mo(m,lo=.33,a=.16,b=.70,fs=3.,br=(2.,1.8),dsc=.58,stroke=17,tau=.85); half=float((m.f.PB-m.f.PT).max()/2*KK); F=floor_of(m,.10); R=floor_of(m,.022); T=.30
    s.cruise(5.,[Kick(.2,1.,1,.070,T,.55,6),Kick(1.25,1.,-1,.072,T,.6,-7),Kick(2.4,1.,1,.066,T,.5,5),Kick(3.5,1.5,-1,.074,T,.7,-6),Kick(4.6,.5,1,.055,T,.25,2)],'泳ぎ','底の近くを、短く尾を打っては滑って進む。','底の近くで暮らすことは本種の記載（抜粋）、泳ぎ方は推定',floor=F)
    out=[s.clips[-1]]
    out.append(rest(s,R,'着底','砂泥の底すれすれに止まり、腹びれと胸びれを開いて休む。','底生の生活は本種の記載（抜粋）、姿勢は推定',tilt=-1.))
    # 底をついばみ、砂をえらから出す
    D=7.; PK=[1.6,2.7,4.1]; dn=lambda t:sst(.5,1.4,t)*(1-sst(4.8,6.2,t)); st=lambda t:sum(.022*pulse(t,p,.10,.3) for p in PK)
    pi=[(0,2),(.5,5),(1.35,27),(2.0,29),(2.4,23),(2.7,29),(3.2,25),(3.7,22),(4.1,29),(4.7,23),(5.5,-6),(6.3,2),(7,2)]
    gp=lambda t:sum(win(t,p,p+.12,.06,.09)+.4*win(t,p+.38,p+.5,.06,.1) for p in PK)
    fp=float(F); base=lambda t:fp+s.dsn*np.sin(np.radians(keyed(t,pi)))+half*.42*np.cos(np.radians(keyed(t,pi)))+.012
    out.append(go(s,'Forage',D,'底の摂餌','頭を下げて底をついばみ、口に入った砂をえらから出す。','推定。砂をえらから出すことは近縁のゼゼラの飼育系資料の抜粋だけが根拠',[Kick(.5,1.,1,.05,.28,0),Kick(5.2,1.,-1,.05,.28,0)],50,pi=pi,ya=[(0,0),(2.1,0),(2.6,-12),(3.4,-12),(3.9,8),(4.8,8),(5.8,0),(7,0)],y=lambda t:dn(t)*base(t)-st(t)*.6,z=lambda t:.10*dn(t)+st(t)*.6,spread=lambda t:.15+.3*dn(t),scull=.8,erect=.5,pel=lambda t:.5+.4*dn(t),gape=lambda t:9*gp(t),floor=F,puff=PK,gill=[p+.45 for p in PK]))
    out.append(school(s,6.,[Kick(.2,1.,1,.066,T,.5,10),Kick(1.3,.5,-1,.06,T,.34,-7),Kick(2.2,1.,1,.066,T,.5,5),Kick(3.2,1.,-1,.068,T,.5,-14),Kick(4.3,.5,1,.06,T,.34,9),Kick(5.2,.5,-1,.055,T,.28,-3)],'群れ','数匹で底の近くを、間をあけてゆっくり進む。','群れることは飼育記録など（抜粋）、間隔と速さは推定',floor=F))
    s.hover(6.,[Kick(1.8,.5,1,.026,.36,.05,7,down=.2),Kick(4.3,.5,-1,.026,.36,.05,-7,down=.2)],'定位','底の少し上で、胸びれを動かして留まる。','推定',floor=F,erect=.8); out.append(s.clips[-1])
    if male:
        u=lambda t:win(t,.9,5.0,.4,.6)
        out.insert(1,go(s,'Guard',7.,'縄張り','雄が背びれを立て、近づく相手へ短く突進して戻る。','縄張りと卵の保護は繁殖期（4〜7月上旬）の雄の記載（抜粋）。通常体色の雄に付けた。動きは推定',[Kick(2.0,1.5,1,.075,.2,0),Kick(5.2,1.,-1,.05,.3,0)],50,ya=[(0,0),(1.2,-8),(2.0,-8),(2.6,6),(4.2,8),(6,0),(7,0)],z=[(0,0),(2.0,-.01),(2.5,.24),(3.6,.24),(6.4,0),(7,0)],bend=wave(lambda t:1.2*u(t),1.5,.3,.14),spread=lambda t:.15+.45*win(t,2.5,3.6,.15,.5),scull=.8,erect=lambda t:.4+.95*u(t),pel=lambda t:.4+.6*u(t),floor=F))
    s.escape('逃避','C字に曲げて反転し、底に沿って一気に離れる。',CS,s1=.028,s2=.036,ang=94,T=.115,go=.6,floor=F); out.append(s.clips[-1])
    return out
