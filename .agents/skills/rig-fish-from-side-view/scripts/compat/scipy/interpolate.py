import numpy as np
class PchipInterpolator:
    def __init__(s,x,y):
        x=np.asarray(x,float); y=np.asarray(y,float); s.sh=y.shape[1:]; y=y.reshape(len(x),-1); h=np.diff(x)[:,None]; d=np.diff(y,axis=0)/h; m=np.zeros_like(y)
        if len(x)==2: m[:]=d[0]
        else:
            w1=2*h[1:]+h[:-1]; w2=h[1:]+2*h[:-1]; a,b=d[:-1],d[1:]; ok=a*b>0
            with np.errstate(all='ignore'): m[1:-1]=np.where(ok,(w1+w2)/(w1/np.where(ok,a,1)+w2/np.where(ok,b,1)),0)
            def end(h0,h1,d0,d1): v=((2*h0+h1)*d0-h0*d1)/(h0+h1); v=np.where(v*d0<=0,0,v); return np.where((d0*d1<0)&(abs(v)>3*abs(d0)),3*d0,v)
            m[0]=end(h[0],h[1],d[0],d[1]); m[-1]=end(h[-1],h[-2],d[-1],d[-2])
        s.x,s.y,s.m,s.h=x,y,m,h
    def __call__(s,q):
        q=np.asarray(q,float); f=q.ravel(); i=np.clip(np.searchsorted(s.x,f,'right')-1,0,len(s.x)-2); h=s.h[i]; t=((f-s.x[i])[:,None])/h; r=(1+2*t)*(1-t)**2*s.y[i]+t*(1-t)**2*h*s.m[i]+t*t*(3-2*t)*s.y[i+1]+t*t*(t-1)*h*s.m[i+1]; return r.reshape(q.shape+s.sh)
