"""Pinned licensed glTF fox: full indexed-by-draw mesh, texture and independent original inverse binds."""
import hashlib,io,struct
from pathlib import Path
import numpy as np
from PIL import Image
from tools import robot_motion as rm
SHA='d97044e701822bac5a62696459b27d7b375aada5de8574ed4362edbba94771f7'
REF='6927e3f720516e33929f0361d564a2c075f4b3d2'
# The sole proxies derive from bound mesh vertices, not FK origins several units above the ground.
CHAINS=[(9,10,11),(12,13,14),(18,19,21),(22,23,25)]
JOINTS=[j for a,b,_ in CHAINS for j in (a,b)]
class Fox:
 def __init__(self,path):
  b=Path(path).read_bytes()
  if hashlib.sha256(b).hexdigest()!=SHA:raise ValueError('expected pinned Khronos Fox GLB')
  g,a=rm.decode(b);self.g=g;self.samples=a;self.sequences=rm.sequences(g,a);self.asset=Path(path);data=b[28+struct.unpack_from('<I',b,12)[0]:]
  def get(i):
   ac=g['accessors'][i];v=g['bufferViews'][ac['bufferView']];dtype=np.dtype({5126:'<f4',5123:'<u2'}[ac['componentType']]);width={'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[ac['type']]
   return np.ndarray((ac['count'],width),dtype=dtype,buffer=data,offset=ac.get('byteOffset',0)+v.get('byteOffset',0),strides=(v.get('byteStride',width*dtype.itemsize),dtype.itemsize)).copy()
  pr=g['meshes'][0]['primitives'][0];at=pr['attributes'];self.p=get(at['POSITION']);self.uv=get(at['TEXCOORD_0']);self.indices=get(at['JOINTS_0']);w=get(at['WEIGHTS_0']).astype(float);self.weights=w/w.sum(1)[:,None];self.h=float(np.ptp(self.p[:,1]))
  sk=g['skins'][0];self.nodes=np.array(sk['joints']);self.inv=get(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
  raw=g['bufferViews'][g['images'][0]['bufferView']];self.texture=np.asarray(Image.open(io.BytesIO(data[raw['byteOffset']:raw['byteOffset']+raw['byteLength']])).convert('RGB'))
  self.sole={};self.soleIds={};dominant=self.nodes[self.indices[np.arange(len(w)),w.argmax(1)]]
  for _,_,tip in CHAINS:
   ids=np.flatnonzero((dominant==tip)&(w.max(1)>=.95));low=self.p[ids,1].min();ids=ids[self.p[ids,1]<=low+.015*self.h];self.soleIds[tip]=ids
   bind=np.r_[self.p[ids].mean(0),1];self.sole[tip]=self.inv[np.where(self.nodes==tip)[0][0]]@bind
 def mesh(self,mat):
  m=(mat[self.nodes]@self.inv)[self.indices]
  h=np.c_[self.p,np.ones(len(self.p))]
  return (np.einsum('vkij,vj->vki',m,h)[:,:,:3]*self.weights[:,:,None]).sum(1)
 def feet(self,mat):return np.stack([(mat[:,tip]@self.sole[tip])[:,:3] for _,_,tip in CHAINS],axis=1)
 def image(self,mat):
  import cv2
  world=self.mesh(mat);right=np.array([.87,0,.49]);up=np.array([-.08,.987,.14]);eye=np.cross(right,up)
  scl=1.45;pix=np.c_[111+scl*(world@right),135-scl*(world@up)].reshape(-1,3,2);points=world.reshape(-1,3,3);z=points.mean(1)@eye
  uv=self.uv.reshape(-1,3,2).mean(1)%1;h,w=self.texture.shape[:2];col=self.texture[(uv[:,1]*h).astype(int),(uv[:,0]*w).astype(int)].astype(float)
  n=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0]);n/=np.maximum(1e-10,np.linalg.norm(n,axis=1))[:,None];brightness=.5+.5*np.abs(n@np.array([.35,.79,.50]))
  img=np.zeros((148,220,3),np.uint8);img[:]=[23,37,46];img[135:137]=[58,86,86]
  for i in np.argsort(z,kind='stable'):cv2.fillConvexPoly(img,np.rint(16*pix[i]).astype('int32'),tuple(map(int,col[i]*brightness[i])),shift=4)
  return img
