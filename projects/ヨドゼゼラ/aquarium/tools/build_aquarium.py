"""承認済みのレイアウト・GLB・素材画像から水槽ページを組み立てる。
使い方: python3 build_aquarium.py 出力フォルダ
出力: index.html（同じフォルダの js・img を読む）と aquarium-offline.html（1ファイル、通信不要）"""
import base64,io,json,re,shutil,struct,sys
from pathlib import Path
import numpy as np
from PIL import Image
AQ=Path(__file__).resolve().parents[1]; P=AQ.parent; SK=P.parents[1]/'.agents/skills'; OUT=Path(sys.argv[1]); (OUT/'img').mkdir(parents=True,exist_ok=True)
GLB={'雄':'yodo_m-v1','雌':'yodo_f-v3'}; KEY={'雄':'m','雌':'f'}
def light(b):
    """画像だけを半分の大きさにした軽量版。形・骨・動きは変えない"""
    n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); B=b[28+n:]; im={i['bufferView']:i for i in j['images']}; out=bytearray()
    for k,v in enumerate(j['bufferViews']):
        d=B[v.get('byteOffset',0):][:v['byteLength']]
        if k in im:
            I=Image.open(io.BytesIO(d)); f=I.format; I=I.resize((I.width//2,I.height//2),Image.LANCZOS); s=io.BytesIO(); I.save(s,f,**({'quality':90} if f=='JPEG' else {'optimize':True})); d=s.getvalue()
        out+=b'\0'*(-len(out)%4); v['byteOffset']=len(out); v['byteLength']=len(d); out+=d
    out+=b'\0'*(-len(out)%4); j['buffers'][0]['byteLength']=len(out); J=json.dumps(j,ensure_ascii=False,separators=(',',':')).encode(); J+=b' '*(-len(J)%4)
    return b'glTF'+struct.pack('<II',2,28+len(J)+len(out))+struct.pack('<I',len(J))+b'JSON'+J+struct.pack('<I',len(out))+b'BIN\0'+bytes(out)
def defringe(I):
    """切り抜きの縁に残った背景の白を、内側の色で置き換える（アルファは変えない）"""
    a=np.asarray(I.convert('RGBA')).astype(np.float32)/255; al=a[...,3]; c=a[...,:3]; sat=1-c.min(-1)/np.maximum(c.max(-1),1e-3); w=np.where(al>.9,1,0)*np.clip(sat*3-.5,.0,1)+1e-6
    def bl(x,r):
        for ax in (0,1):
            y=np.cumsum(np.pad(x.astype(np.float64),[(r+1,r) if k==ax else (0,0) for k in (0,1)]),ax); n=x.shape[ax]; x=(np.take(y,range(2*r+1,2*r+1+n),ax)-np.take(y,range(n),ax))/(2*r+1)
        return x
    out=c.copy(); todo=np.ones(al.shape,bool)
    for r in (2,5,14,60):
        W=bl(w,r); ok=todo&(W>.02); m=np.stack([bl(c[...,k]*w,r)/np.maximum(W,1e-6) for k in range(3)],-1)
        keep=np.clip(sat*2.6-.35,0,1)*(al>.9) if r==2 else np.zeros_like(al); out[ok]=(m*(1-keep[...,None])+c*keep[...,None])[ok]; todo&=~ok
    return Image.fromarray((np.dstack([np.clip(out,0,1),al])*255+.5).astype(np.uint8),'RGBA')
L=json.loads((P/'layout/v1/layout.json').read_text())
for f,(h,s) in zip(L['fish'],[('reed-1','guard'),(None,'hover'),('wood-1','rest'),(None,'forage')]): f.update(start=s,**({'home':h} if h else {}))
TX=AQ/'textures'; S={}
for n in ['background.jpg','floor.jpg','stone-gray.jpg','stone-brown.jpg','wood.jpg','reed.png','hornwort.png','trapa.png','leaves.png']:
    I=Image.open(TX/n); S[n]=I.size; k=n.split('.')[0]
    if n.endswith('png'): I=defringe(I)
    if k=='reed':      # 茎だけの帯（水中の茎に使う）と、葉の画像で茎が通る位置
        q=np.asarray(I); h=q.shape[0]; TV=.36; cx=lambda y:(q[y,:,3]*np.arange(q.shape[1])*(abs(np.arange(q.shape[1])-.465*q.shape[1])<16)).sum()/max(1,(q[y,:,3]*(abs(np.arange(q.shape[1])-.465*q.shape[1])<16)).sum())
        rows=[q[y,int(round(cx(y)))-2:int(round(cx(y)))+3,:3] for y in range(int(h*.68),h-4)]; b=np.stack(rows); b=np.concatenate([b,b[::-1]]); Image.fromarray(b).resize((16,1024),Image.LANCZOS).save(OUT/'img/reed-stem.webp',quality=92)
        TU=float(np.mean([cx(int(h*(1-TV))-i) for i in range(6)])/q.shape[1])
    I.save(OUT/'img'/(k+'.webp'),quality=88,method=5,exact=True)
asp=lambda n:S[n][0]/S[n][1]; meta={'layout':L,'baseU':{'hornwort':.4991},'topU':TU,'topV':TV,'aspect':{'reed':asp('reed.png'),'hornwort':asp('hornwort.png')}}
names=[p.stem for p in sorted((OUT/'img').glob('*.webp'))]
lib='(()=>{\n'+'\n'.join(re.sub(r'^export ','',(SK/'build-aquarium-from-fish-model/assets'/f).read_text(),flags=re.M) for f in ['aquarium-state.mjs','mobile-quality.mjs'])+'\nwindow.AquariumLib={createAquariumState,chooseAquariumQuality,aquariumDrawingSize};})();\n'
(OUT/'lib.js').write_text(lib); app=(AQ/'src/app.js').read_text(); (OUT/'app.js').write_text(app); three=(SK/'fish-to-3d-aquarium/assets/three-offline.js').read_text(); (OUT/'three-offline.js').write_text(three)
b64={}
for s,n in GLB.items():
    b=(P/'species/biwia-yodoensis/model/glb'/(n+'.glb')).read_bytes()
    for q,d in (('standard',b),('light',light(b))): b64[s,q]=base64.b64encode(d).decode(); (OUT/f'fish-{KEY[s]}-{q}.js').write_text(f'window.__glb="{b64[s,q]}";')
A='window.AQUARIUM_ASSETS=Object.assign('+json.dumps(meta,ensure_ascii=False)+','
page=(AQ/'src/page.html').read_text(); head='<!DOCTYPE html>\n<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
def wrap(sc): h,b=page.split('</style>',1); return head+h+'</style></head><body data-mode="view">'+b.replace('__SCRIPTS__',sc)+'</body></html>\n'
js=lambda s:'<script>'+s.replace('</script','<\\/script')+'</script>\n'
on=A+'{textures:'+json.dumps({n:f'img/{n}.webp' for n in names})+',model:(s,q)=>new Promise((ok,no)=>{const e=document.createElement("script");e.src="fish-"+(s==="雄"?"m":"f")+"-"+q+".js";e.onload=()=>{const g=window.__glb;window.__glb=null;e.remove();ok(g)};e.onerror=()=>no(new Error("魚のモデル"));document.head.append(e)})});'
(OUT/'index.html').write_text(wrap(js(on)+''.join(f'<script src="{f}"></script>\n' for f in ['three-offline.js','lib.js','app.js'])))
off=A+'{textures:'+json.dumps({n:'data:image/webp;base64,'+base64.b64encode((OUT/'img'/(n+'.webp')).read_bytes()).decode() for n in names})+',model:async s=>window.__fish[s]});window.__fish='+json.dumps({s:b64[s,'light'] for s in GLB},ensure_ascii=False)+';'
(OUT/'aquarium-offline.html').write_text(wrap(js(off)+js(three)+js(lib)+js(app)))
for p in sorted(OUT.rglob('*')):
    if p.is_file(): print(p.relative_to(OUT),round(p.stat().st_size/1e6,2),'MB')
