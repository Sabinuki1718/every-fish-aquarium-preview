import numpy as np
def ss(a,b,v): t=np.clip((v-a)/(b-a),0,1); return t*t*(3-2*t)
def classify(P,T):
  x,y,z=P.T; az=np.abs(z)
  back=np.interp(x,[-0.05,0.0,0.37,0.5],[0.132,0.13,0.062,0.062])
  belly=np.interp(x,[-0.05,0.0,0.37,0.5],[-0.105,-0.105,-0.005,-0.005])
  w=np.zeros(len(P)); part=np.zeros(len(P),int)
  dors=ss(0.004,0.03,y-back)*ss(-0.02,0.01,x)*(x<0.385)
  anal=ss(0.004,0.03,belly-y)*ss(-0.03,0.0,x)*(x<0.385)
  caud=ss(0.375,0.41,x)
  thin=T<0.03
  pect=ss(0.075,0.10,az)*(x<-0.03)*(x>-0.32)*(y<-0.02)
  pelv=((x>-0.17)&(x<-0.0)&(y<-0.11)).astype(float)*ss(-0.105,-0.125,y)
  barb=((x<-0.44)&(T<0.012)&(y>-0.03)).astype(float)
  for k,arr in enumerate([dors,anal,caud,pect,pelv,barb],1):
    m=arr>w; w=np.where(m,arr,w); part=np.where(m&(arr>0.01),k,part)
  return w,part
