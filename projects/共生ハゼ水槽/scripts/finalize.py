"""Orient (+Y length/head, +Z dorsal) -> (head -X, dorsal +Y), scale to real length, one atlas, write GLB."""
import sys,json,struct,io,numpy as np
from PIL import Image
def read(path):
    d=open(path,'rb').read();jl=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+jl]);b=d[20+jl+8:]
    def acc(i):
        a=j['accessors'][i];bv=j['bufferViews'][a['bufferView']];o=bv.get('byteOffset',0)+a.get('byteOffset',0)
        n={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']];dt={5126:np.float32,5125:np.uint32,5123:np.uint16}[a['componentType']]
        x=np.frombuffer(b,dt,a['count']*n,o);return x.reshape(-1,n) if n>1 else x
    imgs=[]
    for im in j['images']:
        bv=j['bufferViews'][im['bufferView']];o=bv.get('byteOffset',0);imgs.append(Image.open(io.BytesIO(b[o:o+bv['byteLength']])))
    prims=[]
    for m in j['meshes']:
        for p in m['primitives']:
            mat=j['materials'][p['material']];ti=j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
            prims.append(dict(name=m['name'],P=acc(p['attributes']['POSITION']).copy(),N=acc(p['attributes']['NORMAL']).copy(),UV=acc(p['attributes']['TEXCOORD_0']).copy(),I=acc(p['indices']).reshape(-1,3).copy(),img=ti))
    return prims,imgs
def orient(P,length):
    Q=np.stack([-P[:,1],P[:,2],-P[:,0]],1)
    lo,hi=Q.min(0),Q.max(0);c=(lo+hi)/2;s=length/(hi[0]-lo[0])
    return Q,c,s
def write(dst,parts,atlas,meta):
    blobs=[];views=[];accs=[];mats=[];meshes=[];nodes=[]
    def add(b,target=None):
        o=sum(len(x) for x in blobs);blobs.append(b+b'\0'*((-len(b))%4));v={'buffer':0,'byteOffset':o,'byteLength':len(b)}
        if target:v['target']=target
        views.append(v);return len(views)-1
    def acc(arr,typ,comp,target,mm=False):
        arr=np.ascontiguousarray(arr);a={'bufferView':add(arr.tobytes(),target),'componentType':comp,'count':len(arr),'type':typ}
        if mm:a['min']=arr.min(0).tolist();a['max']=arr.max(0).tolist()
        accs.append(a);return len(accs)-1
    bio=io.BytesIO();atlas.convert('RGB').save(bio,'JPEG',quality=90);iv=add(bio.getvalue())
    for pt in parts:
        m={'name':pt['name'],'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'baseColorFactor':list(pt.get('tint') or (1,1,1))+[pt.get('opacity',1)],'metallicFactor':0,'roughnessFactor':0.8},'doubleSided':True}
        if pt.get('opacity',1)<1:m['alphaMode']='BLEND'
        mats.append(m)
        pr={'attributes':{'POSITION':acc(pt['P'].astype(np.float32),'VEC3',5126,34962,True),'NORMAL':acc(pt['N'].astype(np.float32),'VEC3',5126,34962),'TEXCOORD_0':acc(pt['UV'].astype(np.float32),'VEC2',5126,34962)},'indices':acc(pt['I'].astype(np.uint32).ravel(),'SCALAR',5125,34963),'material':len(mats)-1}
        meshes.append({'name':pt['name'],'primitives':[pr]});nodes.append({'name':pt['name'],'mesh':len(meshes)-1})
    root={'name':meta['name'],'children':list(range(len(nodes))),'extras':{'units':'meters','forward':'-X','up':'+Y',**meta.get('extras',{})}}
    nodes.append(root)
    g={'asset':{'version':'2.0','generator':'every-fish-aquarium (edited from user-provided Tripo model)'},'scene':0,'scenes':[{'nodes':[len(nodes)-1]}],
       'nodes':nodes,'meshes':meshes,'materials':mats,'textures':[{'source':0,'sampler':0}],'samplers':[{'magFilter':9729,'minFilter':9987}],
       'images':[{'bufferView':iv,'mimeType':'image/jpeg'}],'accessors':accs,'bufferViews':views}
    binb=b''.join(blobs);g['buffers']=[{'byteLength':len(binb)}]
    js=json.dumps(g,ensure_ascii=False).encode();js+=b' '*((-len(js))%4)
    open(dst,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(binb))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(binb),0x004E4942)+binb)
if __name__=='__main__':
    kind,src,dst,length=sys.argv[1],sys.argv[2],sys.argv[3],float(sys.argv[4])
    prims,imgs=read(src)
    allP=np.concatenate([p['P'] for p in prims])
    _,c,s=orient(allP,length)
    if kind=='goby':
        body=imgs[0].convert('RGB');fins=imgs[1].convert('RGB')  # fins atlas 512x512: left pectoral, right pelvic
        W=body.size[0];strip=fins.resize((W,W//4))
        atlas=Image.new('RGB',(W,W+W//4));atlas.paste(body,(0,0));atlas.paste(strip,(0,W));H=W+W//4
        parts=[]
        b=prims[0];uv=b['UV'].copy();uv[:,1]=uv[:,1]*W/H
        parts.append(dict(name='body',P=(orient(b['P'],1)[0]-c)*s,N=orient(b['N'],1)[0],UV=uv,I=b['I']))
        f=prims[1];uv=f['UV'].copy();isp=uv[:,0]<0.5
        uv[:,1]=(W+uv[:,1]*(W//4))/H
        # split fins into pectoral / pelvic by uv.x
        for nm,sel,op in (('pectoral_fins',True,0.32),('pelvic_fins',False,0.8)):
            vm=(isp==sel);tri=f['I'][vm[f['I']].all(1)];used=np.unique(tri);rm=-np.ones(len(uv),int);rm[used]=np.arange(len(used))
            parts.append(dict(name=nm,P=(orient(f['P'][used],1)[0]-c)*s,N=orient(f['N'][used],1)[0],UV=uv[used],I=rm[tri],opacity=op))
        write(dst,parts,atlas,{'name':'amblyeleotris-diagonalis','extras':{'species':'Amblyeleotris diagonalis','name_ja':'ハチマキダテハゼ','total_length_m':length}})
    else:
        p=prims[0]
        write(dst,[dict(name='body',P=(orient(p['P'],1)[0]-c)*s,N=orient(p['N'],1)[0],UV=p['UV'],I=p['I'])],imgs[p['img']],{'name':'alpheus-bellulus','extras':{'species':'Alpheus bellulus','name_ja':'ニシキテッポウエビ','length_incl_chelae_m':length}})
    print('ok',dst)
