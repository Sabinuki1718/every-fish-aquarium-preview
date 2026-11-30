import sys,json,struct,io,numpy as np
sys.path.insert(0,sys.path[0])
from glbio import load
from PIL import Image,ImageDraw,ImageFilter
src,anal_fixed,dst,texdir=sys.argv[1:5]
j,P,UV,I,img=load(src)
N=None
d0=open(src,'rb').read()
# normals from original
jl=struct.unpack('<I',d0[12:16])[0];jj=json.loads(d0[20:20+jl]);b0=d0[20+jl+8:]
a=jj['accessors'][jj['meshes'][0]['primitives'][0]['attributes']['NORMAL']];bv=jj['bufferViews'][a['bufferView']]
N=np.frombuffer(b0,np.float32,a['count']*3,bv.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
# --- remove old paired fins
from finsel3 import select_fins3
s=select_fins3(P)
keepT=I[~(s[I].any(1))]
print('removed tris',len(I)-len(keepT))
body_img=load(anal_fixed)[4]  # texture with anal fin recolored
# --- fin builder
def fan(base_pts, dirs, lengths, nu=12, cup=0.0, cupdir=None):
    nv=len(base_pts);V=[];T=[];UVs=[]
    for i in range(nv):
        for k in range(nu+1):
            u=k/nu;p=base_pts[i]+dirs[i]*lengths[i]*u
            if cupdir is not None: p=p+cupdir*cup*np.sin(np.pi*i/(nv-1))*u
            V.append(p);UVs.append([i/(nv-1),u])
    for i in range(nv-1):
        for k in range(nu):
            a=i*(nu+1)+k;b=a+1;c=a+nu+1;e=c+1
            T+= [[a,c,b],[b,c,e]]
    return np.array(V),np.array(T),np.array(UVs)
def rot(v,axis,ang):
    axis=axis/np.linalg.norm(axis);return v*np.cos(ang)+np.cross(axis,v)*np.sin(ang)+axis*np.dot(axis,v)*(1-np.cos(ang))
def body_x(y,z):
    # find body surface x at (y,z) from remaining body verts
    m=(np.abs(P[:,1]-y)<0.01)&(np.abs(P[:,2]-z)<0.008)&(~s)
    return np.abs(P[m,0]).max()
parts=[]
nb=17
for side in (1,-1):
    # pectoral: base vertical line on flank behind opercle
    yb=0.735;zs=np.linspace(-0.040,0.018,nb)
    base=np.array([[side*(body_x(yb,z)-0.004),yb,z] for z in zs])
    out=np.array([side,0,0.0])
    dirs=[];L=[]
    for i,z in enumerate(zs):
        t=i/(nb-1)  # 0 lower .. 1 upper
        ang=np.radians(-38+70*t)  # spread in body-side plane (down..up)
        dv=np.array([0,-np.cos(ang),np.sin(ang)])
        dv=rot(dv,np.array([0,0,1.0]),side*np.radians(18))  # flare outward from flank
        dirs.append(dv/np.linalg.norm(dv));L.append(0.17*(0.62+0.38*np.sin(np.pi*(0.15+0.75*t))))
    V,T,U=fan(base,np.array(dirs),L,cup=0.010,cupdir=out)
    if side<0: T=T[:,::-1]
    parts.append(('pect',V,T,U))
    # pelvic: short base on ventral side, fan opens backward-downward (seen as fan from the side)
    zs2=np.linspace(-0.074,-0.056,9);base=np.array([[side*0.022,0.718-0.15*(z+0.074),z] for z in zs2])
    dirs=[];L=[]
    for i in range(9):
        t=i/8;ang=np.radians(-62+34*t)   # below horizontal-back
        dv=np.array([0,-np.cos(ang),np.sin(ang)]);dv=rot(dv,np.array([0,0,1.0]),side*np.radians(14))
        dirs.append(dv/np.linalg.norm(dv));L.append(0.15*(0.7+0.3*np.sin(np.pi*(0.2+0.7*t))))
    V,T,U=fan(base,np.array(dirs),L,nu=10)
    if side<0: T=T[:,::-1]
    parts.append(('pelv',V,T,U))
# --- fin textures (u across rays, v along length)
def fin_tex(col,ray,alpha0,alpha1,nrays,edge=None):
    W=256;H=512;A=np.zeros((H,W,4),np.float32)
    yy,xx=np.mgrid[0:H,0:W];u=xx/(W-1);v=yy/(H-1)
    base=np.array(col,np.float32)
    A[...,:3]=base*(0.92+0.08*v[...,None])
    rr=np.abs(((u*(nrays-1))+0.5)%1-0.5)  # distance to nearest ray
    rw=np.clip(1-rr/0.12,0,1)[...,None]
    A[...,:3]=A[...,:3]*(1-rw*0.6)+np.array(ray,np.float32)*rw*0.6
    al_r=0.15 if alpha0>0.3 else 0.30
    al=alpha0+(alpha1-alpha0)*v+rw[...,0]*al_r
    if edge is not None:
        e=np.clip((v-0.88)/0.1,0,1)[...,None];A[...,:3]=A[...,:3]*(1-e)+np.array(edge,np.float32)*e
    A[...,3]=np.clip(al,0,1)*255
    A[-4:,:,3]*=0.5
    return Image.fromarray(np.clip(A,0,255).astype(np.uint8),'RGBA')
pect=fin_tex((235,240,240),(255,255,255),0.16,0.10,17)
pelv=fin_tex((248,160,100),(255,215,175),0.88,0.62,6)
# atlas: left half pectoral, right half pelvic
atlas=Image.new('RGBA',(512,512));atlas.paste(pect,(0,0));atlas.paste(pelv,(256,0))
atlas.save(texdir+'/goby_fins.png')
# --- assemble fin buffers
FV=[];FT=[];FU=[];off=0
for name,V,T,U in parts:
    uu=U.copy();uu[:,0]=uu[:,0]*0.48+0.01+(0.5 if name=='pelv' else 0);uu[:,1]=uu[:,1]*0.98+0.01
    FV.append(V);FT.append(T+off);FU.append(uu);off+=len(V)
FV=np.concatenate(FV).astype(np.float32);FT=np.concatenate(FT).astype(np.uint32);FU=np.concatenate(FU).astype(np.float32)
FN=np.zeros_like(FV)
for t in FT:
    n=np.cross(FV[t[1]]-FV[t[0]],FV[t[2]]-FV[t[0]]);FN[t]+=n
FN/=np.linalg.norm(FN,axis=1,keepdims=True)+1e-12
# --- write GLB
used=np.unique(keepT);remap=-np.ones(len(P),int);remap[used]=np.arange(len(used))
BP=P[used].astype(np.float32);BN=N[used].astype(np.float32);BU=UV[used].astype(np.float32);BI=remap[keepT].astype(np.uint32)
from holefill import boundary_loops
from holefill2 import fill_flat as fill
Ls=[l for l in boundary_loops(BP,BI) if 0.7<BP[l,1].mean()<0.8 and abs(BP[l,0].mean())>0.02]
print('fill loops',len(Ls))
BP,BN,BU,BI=fill(BP,BN,BU,BI,Ls)
BN/=np.linalg.norm(BN,axis=1,keepdims=True)+1e-12
bj=io.BytesIO();body_img.save(bj,'JPEG',quality=92);bj=bj.getvalue()
fp=io.BytesIO();atlas.save(fp,'PNG');fp=fp.getvalue()
blobs=[];views=[];accs=[]
def add(data,target=None):
    o=sum(len(b) for b in blobs);b=data.tobytes() if hasattr(data,'tobytes') else data
    pad=(-len(b))%4;blobs.append(b+b'\0'*pad);v={'buffer':0,'byteOffset':o,'byteLength':len(b)}
    if target: v['target']=target
    views.append(v);return len(views)-1
def acc(arr,typ,comp,target,minmax=False):
    vi=add(np.ascontiguousarray(arr),target);a={'bufferView':vi,'componentType':comp,'count':len(arr),'type':typ}
    if minmax: a['min']=arr.min(0).tolist();a['max']=arr.max(0).tolist()
    accs.append(a);return len(accs)-1
def prim(Pp,Nn,Uu,Ii,mat):
    return {'attributes':{'POSITION':acc(Pp,'VEC3',5126,34962,True),'NORMAL':acc(Nn,'VEC3',5126,34962),'TEXCOORD_0':acc(Uu,'VEC2',5126,34962)},'indices':acc(Ii.ravel(),'SCALAR',5125,34963),'material':mat}
p0=prim(BP,BN,BU,BI,0);p1=prim(FV,FN,FU,FT,1)
iv0=add(bj);iv1=add(fp)
g={'asset':{'version':'2.0','generator':'every-fish rebuild (source: Tripo, user-provided)'},'scene':0,'scenes':[{'nodes':[0,1]}],
 'nodes':[{'name':'body','mesh':0},{'name':'paired_fins','mesh':1}],
 'meshes':[{'name':'body','primitives':[p0]},{'name':'paired_fins','primitives':[p1]}],
 'materials':[{'name':'body','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0,'roughnessFactor':0.85},'doubleSided':True},
              {'name':'fin_membrane','pbrMetallicRoughness':{'baseColorTexture':{'index':1},'metallicFactor':0,'roughnessFactor':0.6},'doubleSided':True,'alphaMode':'BLEND'}],
 'textures':[{'source':0,'sampler':0},{'source':1,'sampler':0}],'samplers':[{'magFilter':9729,'minFilter':9987}],
 'images':[{'bufferView':iv0,'mimeType':'image/jpeg'},{'bufferView':iv1,'mimeType':'image/png'}],
 'accessors':accs,'bufferViews':views}
binb=b''.join(blobs);g['buffers']=[{'byteLength':len(binb)}]
js=json.dumps(g).encode();js+=b' '*((-len(js))%4)
open(dst,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(binb))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(binb),0x004E4942)+binb)
print('ok',len(BP),len(FV))
