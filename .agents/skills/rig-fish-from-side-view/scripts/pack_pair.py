"""雌雄2つの GLB から、動きを選んで見る確認ページを作る（tanago_pair の動きを持つ GLB 用）。
python3 pack_pair.py 雄.glb 雌.glb 出力フォルダ "題名" "説明" [貝を沈める量=0]
出力: index.html と js（まとめて置く用）、offline.html（1ファイル・通信不要）"""
import base64,json,struct,sys,os,shutil
D=os.path.dirname(os.path.abspath(__file__)); A,B,O,T,N=sys.argv[1:6]; SH=float(sys.argv[6]) if len(sys.argv)>6 else 0; os.makedirs(O,exist_ok=True); X={}
for k,n,v,p in(('m','male','MALE_GLB',A),('f','female','FEMALE_GLB',B)):
    b=open(p,'rb').read(); g=json.loads(b[20:20+struct.unpack('<I',b[12:16])[0]]); X[k]={a['name']:{q:a['extras'][q] for q in('label','note','basis')} for a in g['animations']}
    t=f'const {v}="{base64.b64encode(b).decode()}";'+(f'\nconst EXTRAS={json.dumps(X,ensure_ascii=False)};' if k=='f' else ''); open(f'{O}/{n}.js','w',encoding='utf8').write(t)
shutil.copy(D+'/../../fish-to-3d-aquarium/assets/three-offline.js',O+'/three-offline.js')
h=open(D+'/site/pair.html',encoding='utf8').read()
for a,b in(('__TITLE__',T),('__DESC__',N),('__SHELL__',repr(SH))): h=h.replace(a,b)
open(O+'/index.html','w',encoding='utf8').write(h)
for n in('three-offline','male','female'): h=h.replace(f'<script src="{n}.js"></script>','<script>'+open(f'{O}/{n}.js',encoding='utf8').read().replace('</script','<\\/script')+'</script>')
open(O+'/offline.html','w',encoding='utf8').write(h); print(O,len(h.encode())>>20,'MB')
