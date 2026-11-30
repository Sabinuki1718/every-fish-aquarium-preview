import json,struct,numpy as np,io
from PIL import Image
def load(p):
    d=open(p,'rb').read();jl=struct.unpack('<I',d[12:16])[0];j=json.loads(d[20:20+jl]);bin_=d[20+jl+8:]
    def acc(i):
        a=j['accessors'][i];bv=j['bufferViews'][a['bufferView']];off=bv.get('byteOffset',0)+a.get('byteOffset',0)
        n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];dt={5126:np.float32,5125:np.uint32,5123:np.uint16}[a['componentType']]
        return np.frombuffer(bin_,dt,a['count']*n,off).reshape(a['count'],n) if n>1 else np.frombuffer(bin_,dt,a['count'],off)
    pr=j['meshes'][0]['primitives'][0];P=acc(pr['attributes']['POSITION']);UV=acc(pr['attributes']['TEXCOORD_0']);I=acc(pr['indices']).reshape(-1,3)
    im=j['images'][0];bv=j['bufferViews'][im['bufferView']];img=Image.open(io.BytesIO(bin_[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']]))
    return j,P,UV,I,img
