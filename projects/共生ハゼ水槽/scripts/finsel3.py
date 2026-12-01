import numpy as np
def body_inside(P,margin):
    y=P[:,1];t=np.clip((y-0.55)/(0.78-0.55),0,1)
    a=0.061+0.013*t; zt=0.052+0.004*t; zb=-0.080-0.004*t
    cz=(zt+zb)/2;b=(zt-zb)/2
    n=3.0
    v=(np.abs(P[:,0])/(a+margin))**n+(np.abs(P[:,2]-cz)/(b+margin))**n
    return v<=1
def select_fins3(P,margin=0.0045):
    y=P[:,1]
    return (y>0.545)&(y<0.792)&~body_inside(P,margin)&(np.abs(P[:,0])>0.02)
