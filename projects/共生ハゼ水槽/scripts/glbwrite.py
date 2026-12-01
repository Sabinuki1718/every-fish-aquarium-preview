import json,struct,io,numpy as np
def write(dst,prims,generator='every-fish rebuild'):
    """prims: list of dict(P,N,UV,I,img(PIL),fmt('JPEG'/'PNG'),blend(bool),name)"""
    blobs=[];views=[];accs=[];mats=[];texs=[];imgs=[];meshes=[];nodes=[]
    def add(b,target=None):
        o=sum(len(x) for x in blobs);pad=(-len(b))%4;blobs.append(b+b'\0'*pad);v={'buffer':0,'byteOffset':o,'byteLength':len(b)}
        if target: v['target']=target
        views.append(v);return len(views)-1
    def acc(arr,typ,comp,target,mm=False):
        arr=np.ascontiguousarray(arr);vi=add(arr.tobytes(),target);a={'bufferView':vi,'componentType':comp,'count':len(arr),'type':typ}
        if mm: a['min']=arr.min(0).tolist();a['max']=arr.max(0).tolist()
        accs.append(a);return len(accs)-1
    imgcache={}
    for pr in prims:
        key=id(pr['img'])
        if key not in imgcache:
            b=io.BytesIO();fmt=pr.get('fmt','JPEG');im=pr['img']
            (im.convert('RGB') if fmt=='JPEG' else im).save(b,fmt,**({'quality':92} if fmt=='JPEG' else {}))
            imgs.append({'bufferView':add(b.getvalue()),'mimeType':'image/jpeg' if fmt=='JPEG' else 'image/png'})
            texs.append({'source':len(imgs)-1,'sampler':0});imgcache[key]=len(texs)-1
        m={'name':pr.get('name','mat'),'pbrMetallicRoughness':{'baseColorTexture':{'index':imgcache[key]},'metallicFactor':0,'roughnessFactor':pr.get('rough',0.85)},'doubleSided':True}
        if pr.get('blend'): m['alphaMode']='BLEND'
        mats.append(m)
        p={'attributes':{'POSITION':acc(pr['P'].astype(np.float32),'VEC3',5126,34962,True),'NORMAL':acc(pr['N'].astype(np.float32),'VEC3',5126,34962),'TEXCOORD_0':acc(pr['UV'].astype(np.float32),'VEC2',5126,34962)},
           'indices':acc(pr['I'].astype(np.uint32).ravel(),'SCALAR',5125,34963),'material':len(mats)-1}
        meshes.append({'name':pr.get('name','m'),'primitives':[p]});nodes.append({'name':pr.get('name','m'),'mesh':len(meshes)-1})
    g={'asset':{'version':'2.0','generator':generator},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,
       'materials':mats,'textures':texs,'samplers':[{'magFilter':9729,'minFilter':9987}],'images':imgs,'accessors':accs,'bufferViews':views}
    binb=b''.join(blobs);g['buffers']=[{'byteLength':len(binb)}]
    js=json.dumps(g).encode();js+=b' '*((-len(js))%4)
    open(dst,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(binb))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(binb),0x004E4942)+binb)
def normals_of(path):
    d=open(path,'rb').read();jl=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+jl]);b=d[20+jl+8:]
    a=j['accessors'][j['meshes'][0]['primitives'][0]['attributes']['NORMAL']];bv=j['bufferViews'][a['bufferView']]
    return np.frombuffer(b,np.float32,a['count']*3,bv.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3).copy()
