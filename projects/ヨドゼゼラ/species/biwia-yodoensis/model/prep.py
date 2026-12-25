"""側面図から3D用の写しを作る: 背景を純白にし、腹の縁の灰色を写真のような白銀色へ寄せる（推定）。 python3 prep.py 入力 出力"""
import sys
import numpy as np
from PIL import Image, ImageFilter
im = Image.open(sys.argv[1]).convert('RGB'); A = np.array(im).astype(float); H, W, _ = A.shape
q = Image.fromarray(((A.min(2) < 247)*255).astype('uint8')).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.MaxFilter(9))
A[np.array(q) == 0] = 255
bx = [100, 128, 180, 268, 340, 440, 530, 600, 690, 744, 800, 860, 930, 1000]; by = [484, 494, 504, 512.5, 516.5, 519, 519, 515, 511, 507.5, 499, 488, 482, 485]
y, x = np.mgrid[0:H, 0:W]; b = np.interp(x, bx, by); d = b-y
s = lambda t: np.clip(t, 0, 1)**2*(3-2*np.clip(t, 0, 1))
w = s((34-d)/30)*(d > -1)*s((x-104)/50)*s((985-x)/80)
free = np.ones_like(w)
for a, c in ((276, 436), (536, 682), (756, 915)): free *= 1-s((x-a+6)/6)*s((c+6-x)/6)*(d < 24)*.75
w = (w*free*.62)[..., None]; g = A.mean(2, keepdims=True)
t = np.clip(g*.55+np.array([112, 111, 106.]), 0, 238)
A = A*(1-w)+t*w
# 頭の縁の白いにじみを、4px内側の色で塗る（輪郭の位置は変えない）
import os; sys.path.insert(0, os.environ.get('RIG_COMPAT', ''))
from scipy import ndimage as nd
m = A.min(2) < 236; core = np.array(Image.fromarray((m*255).astype('uint8')).filter(ImageFilter.MinFilter(9))) > 0
j = nd.distance_transform_edt(~core, return_distances=False, return_indices=True); f = A[j[0], j[1]]
f = np.array(Image.fromarray(np.clip(f, 0, 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2))).astype(float)
z = m & ~core & (x < 262)
A[z] = f[z]
# 口: 下面の小さい弧になる細い線を描く（下から見た形は推定）
from PIL import ImageDraw
Z = 8; L = Image.new('L', (60*Z, 40*Z), 0); pts = [(80, 467.6), (82, 467.7), (85, 468.7), (88, 470.4), (91, 472.4), (94, 474.4), (97, 476.4)]
ImageDraw.Draw(L).line([((a-60)*Z, (b-455)*Z) for a, b in pts], fill=255, width=int(1.0*Z), joint='curve')
l = np.array(L.resize((60, 40), Image.BOX)).astype(float)[..., None]/255*.85
A[455:495, 60:120] = A[455:495, 60:120]*(1-l)+np.array([98, 70, 60.])*l
Image.fromarray(np.clip(A, 0, 255).astype('uint8')).save(sys.argv[2])
