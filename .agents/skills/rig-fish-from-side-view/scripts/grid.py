"""元画像に座標の目盛りを重ねて拡大する。python3 grid.py 画像 出力 x0 y0 x1 y1 倍率 目盛り間隔"""
import sys
from PIL import Image,ImageDraw
src,out=sys.argv[1:3]; x0,y0,x1,y1=map(int,sys.argv[3:7]); s=float(sys.argv[7]); step=int(sys.argv[8])
im=Image.open(src).convert('RGB'); print('画像の大きさ',im.width,'x',im.height)
c=im.crop((x0,y0,x1,y1)).resize((int((x1-x0)*s),int((y1-y0)*s)),Image.BICUBIC); d=ImageDraw.Draw(c)
for x in range((x0//step+1)*step,x1,step):
    X=(x-x0)*s; d.line((X,0,X,c.height if x%(step*5)==0 else 10),fill=(255,120,200)); d.text((X+2,12),str(x),fill=(255,0,0))
for y in range((y0//step+1)*step,y1,step):
    Y=(y-y0)*s; d.line((0,Y,c.width if y%(step*5)==0 else 10,Y),fill=(255,120,200)); d.text((12,Y-5),str(y),fill=(255,0,0))
c.save(out)
