import sys,json,struct,io,numpy as np
sys.path.insert(0,sys.path[0])
from glbio import load
from PIL import Image,ImageDraw
def triset(P,I,cond):
    c=cond(P);return I[c[I].all(1)]
def write_glb(src,dst,img):
    d=open(src,'rb').read();jl=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+jl]);bin_=bytearray(d[20+jl+8:])
    im=j['images'][0];bvi=im['bufferView'];bv=j['bufferViews'][bvi];o=bv.get('byteOffset',0);L=bv['byteLength']
    buf=io.BytesIO();img.save(buf,'JPEG',quality=92);nb=buf.getvalue()
    new=bin_[:o]+nb+bin_[o+L:];delta=len(nb)-L;bv['byteLength']=len(nb)
    for b in j['bufferViews']:
        if b is not bv and b.get('byteOffset',0)>o: b['byteOffset']+=delta
    # pad to 4
    while len(new)%4: new+=b'\0'
    j['buffers'][0]['byteLength']=len(new)
    js=json.dumps(j).encode()
    while len(js)%4: js+=b' '
    out=struct.pack('<III',0x46546C67,2,12+8+len(js)+8+len(new))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(new),0x004E4942)+bytes(new)
    open(dst,'wb').write(out)
