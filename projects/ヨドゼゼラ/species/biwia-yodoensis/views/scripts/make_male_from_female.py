"""承認済みの雌 side-v5.png の写しから、背鰭だけを変えて雄の側面図を作る。
後縁をさらに膨らませ、鰭条の先に合わせた小さな鋸歯を付ける。使い方: python3 make_male_from_female.py side-v5.png male-side-v1.png"""
import sys
import numpy as np
from PIL import Image
Z = 4; src = Image.open(sys.argv[1]).convert('RGB'); W, H = src.size
big = np.asarray(src.resize((W*Z, H*Z), Image.LANCZOS)).astype(float)
sm = lambda t: (lambda u: u*u*(3-2*u))(np.clip(t, 0, 1))
x0, x1, y0, y1 = 470, 740, 170, 372
gx, gy = np.meshgrid(np.arange(x0*Z, x1*Z), np.arange(y0*Z, y1*Z)); X = (gx-1.5)/Z; Y = (gy-1.5)/Z
P, Q = np.array([608., 196.]), np.array([706., 352.]); L = np.hypot(*(Q-P)); e = (Q-P)/L; n = np.array([e[1], -e[0]])
s = np.clip(((X-P[0])*e[0]+(Y-P[1])*e[1])/L, -.1, 1.05); d = (X-P[0])*n[0]+(Y-P[1])*n[1]
sc = np.clip(s, 0, 1)
grow = 13.0*np.sin(np.pi*sc)**.75*sm((d+95)/105)                      # 膨らみ（鰭全体へなだらかに）
N = 10; ph = (s*N) % 1; tooth = np.where(ph < .72, ph/.72, (1-ph)/.28)  # 後ろ下がりの小さな歯
env = sm(s/.08)*sm((1.0-s)/.06)
grow = grow+(4.6*(tooth-.5))*env*sm((d-grow+2)/16)
up = 3.0*sm((335-Y)/140)*sm((X-560)/60)                                 # わずかに高く
sx, sy = X-n[0]*grow, Y-n[1]*grow+up
i = np.clip(sx*Z+1.5, 0, W*Z-1.01); j = np.clip(sy*Z+1.5, 0, H*Z-1.01); a, b = i.astype(int), j.astype(int); f, g = (i-a)[..., None], (j-b)[..., None]
o = (big[b, a]*(1-f)+big[b, a+1]*f)*(1-g)+(big[b+1, a]*(1-f)+big[b+1, a+1]*f)*g
# 体の背縁より下は元のまま
back = np.interp(X, [470, 480, 520, 560, 600, 640, 680, 700, 740], [340, 342, 350, 356, 362, 368, 373, 375, 378])
w = sm((back-3-Y)/5)[..., None]; o = o*w+big[y0*Z:y1*Z, x0*Z:x1*Z]*(1-w)
r = np.asarray(Image.fromarray(np.clip(o, 0, 255).astype('uint8')).resize((x1-x0, y1-y0), Image.BOX))
A = np.asarray(src).copy(); A[y0:y1, x0:x1] = r; Image.fromarray(A).save(sys.argv[2])
