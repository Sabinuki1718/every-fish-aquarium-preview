"""python3 check_glb.py out/*.glb : 数値・骨・重み・継ぎ目・口の開きを読み戻して調べる"""
import json,struct,sys,numpy as np
D={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'};N=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)
for p in sys.argv[1:]:
    b=open(p,'rb').read();n=struct.unpack('<I',b[12:16])[0];g=json.loads(b[20:20+n]);B=b[28+n:]
    def A(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];o=v.get('byteOffset',0)+a.get('byteOffset',0);d=np.dtype(D[a['componentType']]);k=N[a['type']];s=v.get('byteStride',0)
        if s and s!=d.itemsize*k: return np.stack([np.frombuffer(B,d,k,o+j*s) for j in range(a['count'])])
        r=np.frombuffer(B,d,a['count']*k,o).reshape(a['count'],k); return r/np.iinfo(d).max if a.get('normalized') else r
    assert struct.unpack('<I',b[8:12])[0]==len(b)
    assert all(np.isfinite(A(i).astype(float)).all() for i in range(len(g['accessors'])))
    J=len(g['skins'][0]['joints'])
    for m in g['meshes']:
        for q in m['primitives']:
            t=q['attributes']
            if 'JOINTS_0' in t: assert A(t['JOINTS_0']).max()<J and abs(A(t['WEIGHTS_0']).sum(1)-1).max()<.01
    w=0;jm={}
    for a in g['animations']:
        for c in a['channels']:
            s=a['samplers'][c['sampler']];t=A(s['input'])[:,0];v=A(s['output']).astype(float);assert (np.diff(t)>0).all() and len(t)==len(v)
            if c['target']['path']=='rotation':
                assert abs(np.linalg.norm(v,axis=1)-1).max()<.01; e=np.degrees(2*np.arccos(min(1,abs(v[0]@v[-1])))); w=max(w,e)
                if g['nodes'][c['target']['node']].get('name')=='Jaw': x=np.degrees(2*np.arcsin(np.clip(v[:,0]*np.sign(v[:,3]),-1,1))); jm[a['name']]=tuple(round(float(z),1) for z in(x.min(),np.median(x),x.max()))
            else: assert abs(v[0]-v[-1]).max()<.005
    print(p,'骨',J,'継ぎ目のずれ(度)',round(float(w),2),'口の開き(度) 最小/中央/最大',jm)
