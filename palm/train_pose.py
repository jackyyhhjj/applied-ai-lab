import sys,zipfile,collections,numpy as np
from pathlib import Path
root=Path(__file__).resolve().parent
import palm as p
z=zipfile.ZipFile(sys.argv[1])
truth=dict(rock='Closed_Fist',paper='Open_Palm',scissors='Victory',none='')
rows=[];data=[]
with p.V.GestureRecognizer.create_from_model_path(str(root/'gesture.task')) as g:
 for f in z.namelist():
  if f.endswith('/'): continue
  x=p.cv2.imdecode(np.frombuffer(z.read(f),np.uint8),1)
  result=g.recognize(p.mp.Image(image_format=p.mp.ImageFormat.SRGB,data=p.cv2.cvtColor(x,p.cv2.COLOR_BGR2RGB)))
  c=result.gestures[0][0] if result.gestures else None
  if result.hand_landmarks:
   h=np.array([(a.x,a.y,a.z) for a in result.hand_world_landmarks[0]])
   data.append((truth[f.split('/')[1]],h,c.category_name,c.score))
  rows.append((truth[f.split('/')[1]],c.category_name if c else '',c.score if c else 0))
from pose import *
from shape import geometry
from sklearn.model_selection import train_test_split
rows=data
y=np.array([a for a,h,c,s in rows])
x=np.stack([feature(h) for a,h,c,s in rows])
labels=np.unique(y)
train,test=train_test_split(np.arange(len(x)),test_size=.25,stratify=y,random_state=417)
def kernel(x):
 d=(x*x).sum(1)
 return np.exp(-.32*(d[:,None]+d[None,:]-2*x@x.T))
w=np.linalg.solve(kernel(x[train])+.1*np.eye(len(train)),(y[train,None]==labels).astype(float))
np.savez_compressed('pose_candidate.npz',x=x[train].astype('f'),w=w.astype('f'),labels=labels)
p=Pose.__new__(Pose)
p.x,p.weights,p.labels=x[train].astype('f'),w.astype('f'),labels
for mode in ('baseline','trained'):
 z=[]
 for i in test:
  a,h,c,s=rows[i]
  if c!='None' and s>=.55:pred=c
  else:pred=geometry(h) if mode=='baseline' else p.predict(h)
  z.append(pred)
 z=np.array(z)
 print(mode,len(train),len(test))
 for l in labels:
  m=y[test]==l
  print(l, m.sum(),(z[m]==l).sum(), 'other',((z[m]!=l)&(z[m]!='')).sum())
