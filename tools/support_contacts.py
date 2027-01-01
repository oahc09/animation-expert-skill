"""Conservative foot-contact editing in application/world coordinates; no controller/force labels required.
Only locked boundary observations can start anchors. Predicted frames may RELEASE one, never invent one.
"""
import numpy as np
def infer(points,known,*,plane_y,body_height,fps=30,capture_height=.055,release_height=.105,stationary_speed=.60,max_hold=5):
 p=np.asarray(points,float);known=np.asarray(known,bool)
 if p.ndim!=2 or p.shape[1]!=3 or len(p)!=len(known) or not np.isfinite(p).all() or not np.isfinite([plane_y,body_height,fps]).all() or min(body_height,fps)<=0:raise ValueError('finite [frame,xyz], body height and frame rate required')
 h=(p[:,1]-plane_y)/body_height
 evidence={}
 # Adjacent observed pairs only; no use of a ground-truth pose inside a masked interval.
 for a,b in zip(np.flatnonzero(known)[:-1],np.flatnonzero(known)[1:]):
  if b!=a+1:continue
  speed=np.linalg.norm((p[b]-p[a])*fps)/body_height
  if max(h[a],h[b])<=capture_height and min(h[a],h[b])>=-.08 and speed<=stationary_speed:
   anchor=(p[a]+p[b])/2;anchor[1]=plane_y
   evidence.setdefault(a,[]).append(anchor);evidence.setdefault(b,[]).append(anchor)
 anchors={};why={}
 for i in np.flatnonzero(~known):
  candidates=[]
  for direction in (-1,1):
   k=i
   while 0<=k<len(p) and not known[k]:k+=direction
   if not 0<=k<len(p) or k not in evidence or abs(k-i)>max_hold:continue
   segment=np.arange(min(k,i),max(k,i)+1)
   target=np.mean(evidence[k],axis=0)
   if np.max(h[segment])>release_height or np.max(np.linalg.norm(p[segment][:,[0,2]]-target[[0,2]],axis=1))>.18*body_height:continue
   candidates.append((abs(k-i),target,direction))
  if not candidates:why[i]='no-supported-boundary';continue
  if len(candidates)>1 and np.linalg.norm(candidates[0][1]-candidates[1][1])>.08*body_height:
   why[i]='conflicting-anchors';continue
  candidates.sort(key=lambda e:e[0]);anchors[i]=candidates[0][1];why[i]='accepted'
 return anchors,why
