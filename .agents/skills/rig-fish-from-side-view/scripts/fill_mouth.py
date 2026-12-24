"""開いた口のすき間に写った背景（白）を暗く塗った写しを作る。元画像は変えない。
python3 fill_mouth.py 元画像 出力.png "x,y x,y ..." [上下に探す幅=10]   点は口の線（吻端側から口角へ）"""
import sys,numpy as np
from PIL import Image
a=np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(float); p=np.array([[float(v) for v in q.split(',')] for q in sys.argv[3].split()]); H=float(sys.argv[4]) if len(sys.argv)>4 else 10
L=a.min(2); m=np.zeros(L.shape)
for x in range(int(p[0,0]),int(p[-1,0])+1):
    y=int(round(np.interp(x,p[:,0],p[:,1])))
    for s in(-1,1):
        for d in range(int(H)+1):
            if L[y+s*d,x]<170: break
            m[y+s*d,x]=1
n=m.copy()
for dy,dx in((0,1),(0,-1),(1,0),(-1,0)): n=np.maximum(n,np.roll(m,(dy,dx),(0,1))*.8)      # 縁の明るいにじみも抑える
o=a*(1-n[...,None])+np.array([58,40,40.])*n[...,None]; Image.fromarray(o.clip(0,255).astype(np.uint8)).save(sys.argv[2]); print('塗った画素',int(m.sum()))
