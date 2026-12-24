"""写真なしの自己テスト。手本の設定の輪郭から仮の絵を描き、4体を作って読み戻す: python3 test_rig.py
作業フォルダは一時領域に作り、場所を表示する（消さない）"""
import os,sys,shutil,subprocess,tempfile
from PIL import Image,ImageDraw
D=os.path.dirname(os.path.abspath(__file__)); E=D+'/../examples'; W=tempfile.mkdtemp(prefix='rigtest_'); os.chdir(W); os.makedirs('src'); sys.dont_write_bytecode=True
for p in ('itasenpara/species_itasen.py','kanehira/species_kanehira.py'): shutil.copy(f'{E}/{p}','.')
sys.path[:0]=[D+'/compat',D]
from species import SP
K=['itasen_m','itasen_f','kane_m','kane_f']
for k in K:
    c=SP[k]; im=Image.new('RGB',(1152,864),'white'); d=ImageDraw.Draw(im); x1=c['body'][1]; tip=c['xr'][1]; y=c['ym']
    d.polygon([(x1-30,y-40),(tip,y-150),(tip-70,y),(tip,y+150),(x1-30,y+40)],fill=(150,150,120))
    for f in c['fins']:
        if f['kind']=='top': a,b,p,q=f['rect']; d.polygon([(a+20,q-60),((a+p)//2,b+15),(p-15,q-20),(p-120,q)],fill=(200,110,130))
        elif f.get('poly'): d.polygon(f['poly'],fill=(200,110,130))
    d.polygon([tuple(q) for q in c['top']]+[tuple(q) for q in c['bot']][::-1],fill=(130,140,150))
    for r in range(6): d.line([(130,y-60+r*22),(x1-60,y-30+r*10)],fill=(110,130,140),width=3)
    ex,ey,er=c['eye']; d.ellipse([ex-er,ey-er,ex+er,ey+er],fill=(190,170,110)); d.ellipse([ex-er*.45,ey-er*.45,ex+er*.45,ey+er*.45],fill=(10,10,14)); im.save(f'src/{k}.png')
with open('species_zz_test.py','w') as h: h.write(f"for _k in {K}: SP[_k]=dict(SP[_k],img=_k+'.png')\n")
P=[subprocess.Popen([sys.executable,D+'/run.py',k],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) for k in K]; bad=0
for p in P: o=p.communicate()[0].strip().splitlines(); print(o[-1][:90]); bad|=p.returncode
if not bad: bad=subprocess.call([sys.executable,'-I',D+'/check_glb.py']+[f'out/{k}.glb' for k in K],stdout=subprocess.DEVNULL)
print('NG' if bad else 'OK','作業フォルダ',W); sys.exit(1 if bad else 0)
