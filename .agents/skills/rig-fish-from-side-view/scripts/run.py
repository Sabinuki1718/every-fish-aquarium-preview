"""python3 <このフォルダ>/run.py key [key...] [-r 模様から作り直す] [-n 動きなし] [-lite 軽量版]
作業フォルダ（src/ species_<key>.py motions_<key>.py がある所）で実行する。模様は work/ に控え、元が変わったときだけ作り直す"""
import sys,os,pickle,hashlib,glob
D=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[D+'/compat',D]; sys.path.insert(2,os.getcwd())   # OpenCV と SciPy の代わりに compat/ を使う
from fg import Fish; from fgm import Model; from species import SP; import mot
def fish(k,redo=False):
    f=Fish(SP[k]); p=f'work/{k}.pkl'; h=hashlib.sha256(open('src/'+SP[k]['img'],'rb').read()+b''.join(open(q,'rb').read() for q in[D+'/fg.py',*sorted(glob.glob('species_*.py'))])).hexdigest()
    if not redo and os.path.exists(p):
        d=pickle.load(open(p,'rb'))
        if d.pop('_h',0)==h: f.__dict__.update({a:v for a,v in d.items() if a not in f.__dict__}); return f
    f.textures(); d={'_h':h}
    if SP[k].get('photo'): Model(f); f.textures(); return f
    for a,v in f.__dict__.items():
        try: pickle.dumps(v); d[a]=v
        except Exception: pass
    pickle.dump(d,open(p,'wb')); return f
if __name__=='__main__':
    ks=[k for k in sys.argv[1:] if not k.startswith('-')]; assert ks,'種のキーを指定する'
    lite='-lite' in sys.argv; os.makedirs('out',exist_ok=True)
    for k in ks:
        m=Model(fish(k,'-r' in sys.argv),lite=lite); c=[] if '-n' in sys.argv else mot.build(m); o=f'out/{k}{"_lite" if lite else ""}.glb'; m.export(o,c); print(o,'三角形',m.tris,'骨',len(m.bn),[(q[0],round(q[1],1)) for q in c],flush=True)
