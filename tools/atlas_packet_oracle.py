"""Oracle in original untrimmed sprite coordinates. It never reads packed atlas bytes or consumes triangles."""
import itertools
import numpy as np
from pathlib import Path
import json,subprocess
CLEAR=np.uint8([21,32,45,160])
def cases():
 for mirror,rot,pma,nested,blend in itertools.product((False,True),('upright','cw'),(False,True),(False,True),('over','add','multiply','screen','mixed')):
  yield dict(mirror=mirror,orientation=rot,pma=pma,nested=nested,blend=blend)
def caseid(x):return f"{int(x['mirror'])}-{x['orientation']}-{int(x['pma'])}-{int(x['nested'])}-{x['blend']}"
def texel(k,u,v):
 if k=='A':return np.array([41+29*u,47+52*v,173-13*u,[48,103,170,234][(u+v)%4]],int)
 return np.array([210-24*u,169-31*v,51+17*u+12*v,[221,88,152,63][(2*u+v)%4]],int)
def page(k,rot,pma):
 raw=np.zeros((16,16,4),np.uint8)
 for u,v in itertools.product(range(6),range(4)):
  t=texel(k,u,v);t[:3]=((t[:3]*t[3]+127)//255) if pma else t[:3]
  if rot=='cw':raw[4+u,3+3-v]=t
  else:raw[4+v,3+u]=t
 return raw
def expected(c):
 image=np.tile(CLEAR,(32,32,1));op=c['blend'];opacity=.8*(.75*.60 if c['nested'] else 1.)
 for y,x in itertools.product(range(32),range(32)):
  xx=31-x if c['mirror'] else x;mask=(2<=xx<26 and 3<=y<11) or (2<=xx<12 and 3<=y<24)
  for slot,(kind,ax,ay) in enumerate([('A',6,8),('B',10,9),('A',12,12),('B',18,21)]):
   u=(xx-ax+3)//3;v=(y-ay+3)//3
   if not (0<=u<6 and 0<=v<4 and (slot==3 or mask)):continue
   s=texel(kind,u,v).astype(float)/255;alpha=s[3];premul=np.rint(s[:3]*alpha*255)/255 if c['pma'] else s[:3]*alpha
   src=(premul*[.85,1,.75]+(alpha-premul)*[.1,.06,.04])*opacity;a=alpha*opacity
   dst=image[y,x].astype(float)/255
   mode=['over','add','multiply','screen'][slot] if op=='mixed' else op
   rgb={'over':src+dst[:3]*(1-a),'add':src+dst[:3],'multiply':src*dst[:3]+dst[:3]*(1-a),'screen':src+dst[:3]*(1-src)}[mode]
   image[y,x]=np.rint(255*np.clip(np.r_[rgb,a+dst[3]*(1-a)],0,1)).astype(np.uint8)
 return image
def export(exe):
 d={}
 for pose,orientation in itertools.product(('normal','mirror'),('upright','cw')):
  plate=json.loads(subprocess.check_output([str(exe),pose,orientation]))
  if [p['slots'] for p in plate['packets']]!=[['base'],['veil'],['rim'],['badge']]:raise AssertionError('draw order')
  d[pose+'-'+orientation]=plate
 return d
