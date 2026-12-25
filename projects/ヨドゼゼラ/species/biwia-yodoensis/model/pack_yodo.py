"""確認ページを作る。 python3 pack_yodo.py 雄.glb 雌.glb 出力フォルダ
付属の pack_pair.py / site/pair.html をもとに、貝と求愛を外し、動きの一覧と底の高さをヨドゼゼラに合わせる"""
import json,os,re,struct,subprocess,sys
H=os.path.dirname(os.path.abspath(__file__)); SK=os.path.join(H,'../../../../../.agents/skills/rig-fish-from-side-view/scripts'); A,B,O=sys.argv[1:4]
subprocess.run([sys.executable,SK+'/pack_pair.py',A,B,O,'ヨドゼゼラ 雌雄の3Dモデル','ヨドゼゼラの雌と雄の3Dモデルを、動きを選んで見る確認ページ'],check=True)
fl={}
for k,p in(('m',A),('f',B)):
    b=open(p,'rb').read(); g=json.loads(b[20:20+struct.unpack('<I',b[12:16])[0]]); fl[k]={a['name']:a['extras'].get('floor',-.2) for a in g['animations']}
h=open(O+'/index.html',encoding='utf8').read()
def r(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a); h=h.replace(a,b)
h=re.sub(r"const ACT=\[\[.*?\]\];","const ACT=[['cruise','泳ぐ','Cruise','Cruise'],['forage','底の摂餌','Forage','Forage'],['rest','着底','Rest','Rest'],['hover','定位','Hover','Hover'],['guard','縄張り','Guard','Hover'],['school','群れ','School','School'],['escape','逃げる','Escape','Escape']];const FL="+json.dumps(fl)+";",h,count=1,flags=re.S)
r("F=-.66,YS=-.44","YS=-.44"); r("const st={act:'hover'","let F=-.2;const st={act:'cruise'"); r("who:'pair',sp:1","who:'f',sp:1"); r("mus.visible=nr;floor.position.y=F;","mus.visible=false;F=FL[st.who==='f'?'f':'m'][a[st.who==='f'?3:2]];floor.position.y=F;")
r("st[k]=k==='sp'?+b.dataset.v:b.dataset.v;","st[k]=k==='sp'?+b.dataset.v:b.dataset.v;if(k==='act'&&st.act==='guard'&&st.who==='f')st.who='pair';")
r("['escort','court','spawn'].includes(st.act)","false"); r("if(['hover','watch'].includes(st.act))t[1]-=.2;",""); r("'雄':'雌'}　","'雄（下書き）':'雌'}　")
open(O+'/index.html','w',encoding='utf8').write(h)
for n in('three-offline','male','female'): h=h.replace(f'<script src="{n}.js"></script>','<script>'+open(f'{O}/{n}.js',encoding='utf8').read().replace('</script','<\\/script')+'</script>')
open(O+'/offline.html','w',encoding='utf8').write(h); print(fl)
