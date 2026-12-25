"""側面図v4の写しを局所修正してv5を作る（糸・腹の突起・吻・口・背鰭後縁だけ）。
使い方: python3 fix_v4_to_v5.py side-v4.jpg side-v5.png"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
Z = 4
src = Image.open(sys.argv[1]).convert('RGB')
W, H = src.size
A0 = np.asarray(src).astype(float)
big = np.asarray(src.resize((W*Z, H*Z), Image.LANCZOS)).astype(float)

def sample(a, x, y):                     # x,y は元画像の座標
    x = np.clip(x*Z+(Z-1)/2, 0, a.shape[1]-1.001); y = np.clip(y*Z+(Z-1)/2, 0, a.shape[0]-1.001)
    i, j = x.astype(int), y.astype(int); f, g = (x-i)[..., None], (y-j)[..., None]
    return (a[j, i]*(1-f)+a[j, i+1]*f)*(1-g)+(a[j+1, i]*(1-f)+a[j+1, i+1]*f)*g
def smooth(t):
    t = np.clip(t, 0, 1); return t*t*(3-2*t)
gx, gy = np.meshgrid(np.arange(W*Z), np.arange(H*Z)); X = (gx-(Z-1)/2)/Z; Y = (gy-(Z-1)/2)/Z
out = big.copy()

# ---- 頭部：元の輪郭（糸を除く）
def poly(xs, ys, deg, x0):
    u = np.sqrt(np.maximum(np.array(xs, float)-x0, 0))
    M = np.stack([u**k for k in range(1, deg+1)], 1)
    c = np.linalg.lstsq(M, np.array(ys, float)-ys[0], rcond=None)[0]
    return lambda x: ys[0]+sum(c[k]*np.sqrt(np.maximum(x-x0, 0))**(k+1) for k in range(deg))
XR, TIP0, TIP = 128., 58., 73.
xs = np.arange(59, 141); mk = A0.min(2) < 225
top = np.array([np.where(mk[380:460, x])[0][0]+380 for x in xs], float)
bot = np.array([450+np.where(~mk[450:510, x])[0][0]-1 for x in xs], float)
q = (xs >= 111) & (xs <= 128); bot[q] = np.interp(xs[q], [110, 129], [490, 495])
st = lambda x: np.interp(x, np.r_[58, xs], np.r_[449, top])
sb = lambda x: np.interp(x, np.r_[58, xs], np.r_[449, bot])
# 目標の輪郭は実物写真（photos/01.jpg）の頭を頭長でそろえて写した値
tt = poly([73, 74, 77, 83, 93, 103, 113, 123, 128], [450, 441.5, 435, 426, 412.5, 403.5, 396.5, 390.5, 387.5], 5, TIP)
tb = poly([73, 74, 77, 83, 93, 103, 113, 123, 128], [450, 459, 466, 473, 480, 485.3, 489.6, 493.2, 494.7], 5, TIP)

# 口の長い線を上下の色でならす（元座標）。粒の質感は頬の下から借りる
hd = big.copy()
line_x = np.array([58, 66, 75, 85, 95, 104, 110]); line_y = np.array([459, 463, 466.5, 469.5, 474, 479.5, 482])
half = np.interp(np.arange(W), [58, 64, 95, 106, 113], [3.5, 4.5, 6, 4.5, 0.5])
blur = np.asarray(Image.fromarray(big.astype('uint8')).filter(ImageFilter.GaussianBlur(5*Z/4))).astype(float)
for cx in range(59*Z, 113*Z):
    x = (cx-(Z-1)/2)/Z; m = np.interp(x, line_x, line_y); h = np.interp(x, np.arange(W), half)
    y0 = m-h; y1 = min(m+h, sb(x)-2.0)
    if y1-y0 < 1: continue
    a, b = int(y0*Z), int(y1*Z); t = np.linspace(0, 1, b-a)[:, None]
    c0 = blur[a-2*Z:a, cx].mean(0); c1 = blur[b:b+Z, cx].mean(0)
    base = c0*(1-smooth(t))+c1*smooth(t)
    tex = (big[a+8*Z-8*Z:b, cx]-blur[a:b, cx])*0.25
    w = np.minimum(1, np.minimum(np.arange(b-a), np.arange(b-a)[::-1])/(1.2*Z))[:, None]
    hd[a:b, cx] = (base+tex)*w+hd[a:b, cx]*(1-w)
hb = Image.fromarray(np.clip(hd, 0, 255).astype('uint8'))
x0, x1, y0, y1 = 56*Z, 113*Z, 455*Z, 486*Z
sm = np.asarray(hb.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(3))).astype(float)
rx, ry = X[y0:y1, x0:x1], Y[y0:y1, x0:x1]
dist = np.abs(ry-np.interp(rx, line_x, line_y))/np.interp(rx, np.arange(W), half)
w = (smooth(1.3-dist))[..., None]*0.8
inside = ((ry > st(rx)+2) & (ry < sb(rx)-2))[..., None]
hd[y0:y1, x0:x1] = np.where(inside, sm*w+hd[y0:y1, x0:x1]*(1-w), hd[y0:y1, x0:x1])

# 吻を縮め、輪郭を丸める
r = (slice(370*Z, 512*Z), slice(50*Z, int(XR*Z)))
x, y = X[r], Y[r]
t = np.clip((x-TIP)/(XR-TIP), 0, 1); k = (XR-TIP0)/(XR-TIP)
sx = TIP0+(XR-TIP0)*(k*t+(3-2*k-1)*t**2+(k+1-2)*t**3)/1.0
T, B, s0, s1 = tt(x), tb(x), st(sx)+1.0, sb(sx)-1.0
bl = smooth((x-118)/10)                  # 目の手前で元の輪郭へつなぐ
T = T*(1-bl)+st(x)*bl; B = B*(1-bl)+sb(x)*bl
v = np.clip((y-T)/np.maximum(B-T, .5), 0, 1)
sy = s0+v*(s1-s0)
new = sample(hd, sx, sy)
alpha = smooth(np.minimum(y-T, B-y)/1.6+.5)*(x > TIP-.3)
# 小さな口：吻先より後ろの下面に短い線
mx = np.array([83, 86, 89, 92, 95.]); my = np.array([470.8, 472.6, 474.0, 475.4, 477.2])
dm = np.abs(y-np.interp(x, mx, my)); sh = smooth((x-81)/4)*smooth((97-x)/7)
new = new*(1-(.34*np.exp(-(dm/.8)**2)*sh)[..., None]*np.array([.75, 1, 1.1]))
out[r] = 255*(1-alpha[..., None])+new*alpha[..., None]
# 糸の残り（頭の右側）
r = (slice(488*Z, 506*Z), slice(int(XR*Z), 132*Z)); a = smooth((sb(X[r])-Y[r])/1.6+.5)[..., None]
out[r] = out[r]*a+255*(1-a)

# ---- 腹の突起
r = (slice(500*Z, 516*Z), slice(712*Z, 753*Z)); lim = np.interp(X[r], [712, 722, 738, 752], [511.4, 510.8, 508.6, 506.4])
a = smooth((lim-Y[r])/1.6+.5)[..., None]; out[r] = out[r]*a+255*(1-a)

# ---- 背鰭の後縁：弦に垂直な方向へゆるく押し出す
P, Q = np.array([612., 198.]), np.array([706., 346.]); L = np.hypot(*(Q-P)); e = (Q-P)/L; n = np.array([e[1], -e[0]])
r = (slice(186*Z, 366*Z), slice(520*Z, 735*Z)); x, y = X[r], Y[r]
s = np.clip(((x-P[0])*e[0]+(y-P[1])*e[1])/L, 0, 1); d = (x-P[0])*n[0]+(y-P[1])*n[1]
amp = 9.5*np.sin(np.pi*s)**.9*smooth((d+75)/80)
out[r] = sample(big, x-n[0]*amp, y-n[1]*amp)

res = Image.fromarray(np.clip(out, 0, 255).astype('uint8')).resize((W, H), Image.BOX)
R = np.asarray(res).copy(); keep = np.ones((H, W), bool)   # 修正範囲の外は元の画素のまま
for a, b, c, d in ((370, 512, 50, 132), (500, 516, 712, 753), (186, 366, 520, 735)): keep[a:b, c:d] = False
R[keep] = np.asarray(src)[keep]
Image.fromarray(R).save(sys.argv[2])
