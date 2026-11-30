import sys;sys.path.insert(0,sys.path[0]);from glbio import load;from glbwrite import write,normals_of;import numpy as np
from soft_coral import build
j,P,UV,I,img=load('rock.glb');N=normals_of('rock.glb');keep=np.load('rock_keep.npy')
CP,CN,CU,CI,cimg=build(root=(-0.21,0.2,-0.02),up=(-0.15,1,0.0),height=0.6,lean=np.array([-1.0,0.2,0]))
print('coral verts',len(CP),'tris',len(CI),'bbox',CP.min(0).round(2),CP.max(0).round(2))
write(sys.argv[1],[dict(P=P,N=N,UV=UV,I=I[keep],img=img,name='live_rock'),dict(P=CP,N=CN,UV=CU,I=CI,img=cimg,name='soft_coral',fmt='PNG')])
