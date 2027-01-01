"""Pose search over named public locomotion clips, with a numerical oracle and an authored human target."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from tools import robot_motion as gltf
SRC_SHA='be684571ed655a1b892c2c07e6e2aeca053b606c442d34004adaf1d944090d01'
DST_SHA='12c2b97e95e700783a6a550dc0eee2d7880aeedccef9ae67bc4c5a2f0f2631a2'
BANK=('Idle_Loop','Jog_Fwd_Loop','Walk_Loop','Sprint_Loop','Crouch_Fwd_Loop','Jump_Start','Jump_Loop','Crouch_Idle_Loop','Sitting_Enter','Swim_Fwd_Loop')
HOLD=('Walk_Formal_Loop','Jump_Land','Sitting_Exit','Swim_Idle_Loop')
NAMES={'hips':'pelvis','spine':'spine_01','chest':'spine_02','upperChest':'spine_03','neck':'neck_01','head':'Head'}
for side,suf in [('left','l'),('right','r')]:
 for role,anatomy in [('Shoulder','clavicle'),('UpperArm','upperarm'),('LowerArm','lowerarm'),('Hand','hand'),('UpperLeg','thigh'),('LowerLeg','calf'),('Foot','foot'),('Toes','ball')]:NAMES[side+role]=anatomy+'_'+suf
INTENT={name:group for group,names in {'upright':['Idle_Loop','Walk_Loop','Walk_Formal_Loop','Jog_Fwd_Loop','Sprint_Loop'],'crouch':['Crouch_Idle_Loop','Crouch_Fwd_Loop'],'jump':['Jump_Start','Jump_Loop','Jump_Land'],'sit':['Sitting_Enter','Sitting_Exit'],'swim':['Swim_Fwd_Loop','Swim_Idle_Loop']}.items() for name in names}
FEATURE=['hips','head','leftHand','rightHand','leftFoot','rightFoot','leftToes','rightToes','leftLowerArm','rightLowerArm']
def read_source(p,sha):
 b=Path(p).read_bytes()
 if hashlib.sha256(b).hexdigest()!=sha:raise ValueError('reference content digest mismatch')
 return gltf.decode(b)
def rest(g):
 return tuple(np.array([[n.get(k,default) for n in g['nodes']]],dtype=float) for k,default in [('translation',[0,0,0]),('rotation',[0,0,0,1]),('scale',[1,1,1])])
def bone_names(g):return {n['name']:i for i,n in enumerate(g['nodes'])}
def fw(g,pose):return gltf.matrices(g,pose)
def ro(a):return Rotation.from_matrix(np.array(a,dtype=float))
def tr(r):return r.as_matrix()
def parent(g):return {j:i for i,n in enumerate(g['nodes']) for j in n.get('children',[])}
def order(g):
 def walk(i):
  yield i
  for j in g['nodes'][i].get('children',[]):yield from walk(j)
 return [i for root in g['scenes'][g.get('scene',0)]['nodes'] for i in walk(root)]
def clip_data(g,ac,name,fps=30):
 a=next(x for x in g['animations'] if x['name']==name);end=max(ac(s['input'])[-1,0] for s in a['samplers'])
 times=np.arange(0,end+1e-7,1/fps);p=gltf.sample(g,ac,a,times);return times,p,fw(g,p)
def map_ids(s,d):
 names=bone_names(s);bones=d['extensions']['VRMC_vrm']['humanoid']['humanBones']
 return {k:names[v] for k,v in NAMES.items()},{k:bones[k]['node'] for k in NAMES}
def lengths(w,ids):
 size=lambda a,b:float(np.linalg.norm(w[ids[a],:3,3]-w[ids[b],:3,3]))
 return {part:size('left'+a,'left'+b) for part,a,b in [('thigh','UpperLeg','LowerLeg'),('shin','LowerLeg','Foot'),('upperArm','UpperArm','LowerArm'),('lowerArm','LowerArm','Hand'),('forefoot','Foot','Toes')]}
def feature(w,ids):
 n=len(w);pos=w[:,:,:3,3];root=pos[:,ids['hips']];feet=pos[:,[ids['leftFoot'],ids['rightFoot']]];height=np.sort(feet[:,:,1],axis=None)[max(0,n//12)];speed=np.linalg.norm(np.gradient(feet[:,:,[0,2]],axis=0)*30,axis=-1)
 support=(feet[:,:,1]<height+.07)&(speed<.65);rows=[]
 # Comparison library and queries share world forward (+Z), never claim direction-independent matching.
 for i in range(1,n-9):
  body=(pos[i,[ids[k] for k in FEATURE]]-root[i]).ravel();vel=((pos[i,[ids[k] for k in FEATURE]]-pos[i-1,[ids[k] for k in FEATURE]])*30).ravel()
  future=(root[[i+3,i+6,i+9]]-root[i])[:,[0,2]].ravel()
  rows.append((i,np.r_[body,vel*.12,future*2],support[i]))
 return rows
def playback_decision(query,selected,ids):
 # Bound visible positional departure before any live transition. The authored pose may be sparse in the bank.
 root=ids['hips'];length=np.linalg.norm(query[ids['leftUpperLeg'],:3,3]-query[ids['leftLowerLeg'],:3,3])+np.linalg.norm(query[ids['leftLowerLeg'],:3,3]-query[ids['leftFoot'],:3,3])
 if length<1e-8:raise ValueError('degenerate anatomical reference length')
 err=[np.linalg.norm((selected[j,:3,3]-selected[root,:3,3])-(query[j,:3,3]-query[root,:3,3]))/length for j in ids.values()]
 return dict(decision='PLAY' if np.mean(err)<=.18 and max(err)<=.45 else 'ABSTAIN_KEEP_CURRENT',meanInLegLengths=float(np.mean(err)),peakInLegLengths=float(max(err)),meanLimit=.18,peakLimit=.45)
def search(data,ids):
 samples=[(n,i,x,c) for n in BANK for i,x,c in feature(data[n][2],ids)];X=np.array([r[2] for r in samples]);mu=X.mean(0);sd=np.maximum(X.std(0),.06);X=(X-mu)/sd
 groups={};trees={}
 for j,s in enumerate(samples):groups.setdefault(tuple(s[3]),[]).append(j)
 for k,v in groups.items():groups[k]=np.array(v);trees[k]=cKDTree(X[v])
 rows=[];intentIndex={}
 for n in HOLD:
  for i,q,c in feature(data[n][2],ids)[::3]:
   key=tuple(c)
   if key not in groups:rows.append({'query':n,'frame':i,'status':'NO_COMPATIBLE_CONTACT'});continue
   v=groups[key];query=(q-mu)/sd;ds=np.linalg.norm(X[v]-query,axis=1);best=ds.min();truth=int(v[np.flatnonzero(ds<=best+1e-10)[0]])
   dist,_=trees[key].query(query);near=trees[key].query_ball_point(query,float(dist)+1e-10);chosen=min(int(v[k]) for k in near if np.linalg.norm(X[int(v[k])]-query)<=dist+1e-10)
   if chosen!=truth:raise AssertionError('indexed result differs from independent exhaustive nearest')
   global_best=int(np.argmin(np.linalg.norm(X-query,axis=1)))
   initial=samples[chosen];intent=INTENT[n]
   # No ground-contact semantics in swimming. A dry support mask must not elect an idle stand.
   bucket=(intent,None if intent=='swim' else key)
   if bucket not in intentIndex:
    eligible=np.array([u for u,r in enumerate(samples) if INTENT[r[0]]==intent and (intent=='swim' or tuple(r[3])==key)],dtype=int);intentIndex[bucket]=(eligible,cKDTree(X[eligible]) if len(eligible) else None)
   eligible,service=intentIndex[bucket]
   row=dict(query=n,frame=i,poseOnlySource=initial[0],poseOnlyFrame=initial[1],poseOnlyDistance=float(dist),unconstrainedContactMismatch=tuple(samples[global_best][3])!=key,requestedIntent=intent)
   if not len(eligible):row.update(status='NO_COMPATIBLE_INTENT_AND_CONTACT');rows.append(row);continue
   dist,_=service.query(query);near=service.query_ball_point(query,float(dist)+1e-10)
   chosen=min(int(eligible[k]) for k in near if np.linalg.norm(X[int(eligible[k])]-query)<=dist+1e-10)
   exhaustive=np.linalg.norm(query-X[eligible],axis=1);target=int(eligible[np.flatnonzero(exhaustive<=exhaustive.min()+1e-10)[0]])
   if chosen!=target:raise AssertionError('intent-aware query diverged from independent enumeration')
   row.update(status='MATCH',source=samples[chosen][0],sourceFrame=samples[chosen][1],distance=float(dist),eligible=len(eligible));row['playback']=playback_decision(data[n][2][i],data[row['source']][2][row['sourceFrame']],ids);rows.append(row)
 return {'bankClips':list(BANK),'heldOutClips':list(HOLD),'candidateFrames':len(X),'featureCount':X.shape[1],'requested':len(rows),'retrieved':sum(r['status']=='MATCH' for r in rows),'unconstrainedContactMismatches':sum(r.get('unconstrainedContactMismatch',False) for r in rows),'rows':rows}
def copy_rotation(source,source_rest,target_rest):
 # Relative motion is expressed in a common world orientation. Target rest orientation survives the transfer.
 return source*source_rest.inv()*target_rest
def mapped_pose(s,d,si,di,W):
 F=len(W);st=fw(s,rest(s))[0];dt=fw(d,rest(d))[0];dp=parent(d);src_len=lengths(st,si);dst_len=lengths(dt,di);scale=(dst_len['thigh']+dst_len['shin'])/(src_len['thigh']+src_len['shin'])
 restT=rest(d);pos,rot,scl=[np.tile(a,(F,1,1)) for a in restT];glob={};reverse={v:k for k,v in di.items()}
 for j in order(d):
  par=dp.get(j);P=glob[par] if par is not None else np.broadcast_to(np.eye(4),(F,4,4))
  if j in reverse:
   k=reverse[j];a=si[k]
   world=copy_rotation(ro(W[:,a,:3,:3]),ro(st[a,:3,:3]),ro(dt[j,:3,:3]))
   rot[:,j]=(ro(P[:,:3,:3]).inv()*world).as_quat()
   if k=='hips':
    goal=dt[j,:3,3]+(W[:,a,:3,3]-st[a,:3,3])*scale
    pos[:,j]=np.linalg.solve(P[:,:3,:3],(goal-P[:,:3,3])[...,None])[:,:,0]
  local=np.tile(np.eye(4),(F,1,1));local[:,:3,:3]=Rotation.from_quat(rot[:,j]).as_matrix()*scl[:,j,None,:];local[:,:3,3]=pos[:,j];glob[j]=P@local
 return (pos,rot,scl),scale
def turn(a,b):
 a=np.asarray(a,dtype=float);b=np.asarray(b,dtype=float);na=np.linalg.norm(a);nb=np.linalg.norm(b)
 if min(na,nb)<1e-10:raise ValueError('degenerate segment')
 a=a/na;b=b/nb;cross=np.cross(a,b);sn=np.linalg.norm(cross);co=np.clip(np.dot(a,b),-1,1)
 if sn<1e-10:
  if co>0:return Rotation.identity()
  axis=np.cross(a,np.eye(3)[np.argmin(abs(a))]);return Rotation.from_rotvec(axis/np.linalg.norm(axis)*np.pi)
 return Rotation.from_rotvec(cross*(np.arctan2(sn,co)/sn))
def limb_plane(hip,knee,ankle,goal):
 l1=np.linalg.norm(knee-hip);l2=np.linalg.norm(ankle-knee);v=goal-hip;distance=np.linalg.norm(v)
 if min(l1,l2,distance)<1e-9:raise ValueError('degenerate two-link target')
 direction=v/distance;use=np.clip(distance,abs(l1-l2)+1e-7,l1+l2-1e-7);side=knee-hip-direction*np.dot(knee-hip,direction)
 if np.linalg.norm(side)<1e-8:
  axis=np.eye(3)[np.argmin(np.abs(direction))];side=axis-direction*np.dot(axis,direction)
 side/=np.linalg.norm(side);along=(l1*l1-l2*l2+use*use)/(2*use)
 return hip+direction*along+side*np.sqrt(max(0,l1*l1-along*along)),hip+direction*use,abs(distance-use)
def warp(root,desired,lo,hi,max_shift=.10):
    root=np.asarray(root,dtype=float);desired=np.asarray(desired,dtype=float)
    if root.ndim!=2 or root.shape[1]!=3 or desired.shape!=(3,) or not np.isfinite(root).all() or not np.isfinite(desired).all() or not(0<=lo<hi<len(root)) or not np.isfinite(max_shift) or max_shift<0:raise ValueError('invalid bounded window')
    v=desired-root[hi];length=np.linalg.norm(v);used=v*min(1,max_shift/max(length,1e-12));t=np.clip((np.arange(len(root))-lo)/(hi-lo),0,1);u=t*t*t*(10+t*(-15+6*t));result=root+u[:,None]*used
    return result,float(np.linalg.norm(desired-result[hi]))
def contacts(w,ids):
 out=[];feet=[ids['leftFoot'],ids['rightFoot']];toes=[ids['leftToes'],ids['rightToes']];p=w[:,:,:3,3]
 for side,(ank,toe) in enumerate(zip(feet,toes)):
  # Author did not provide force plates. Estimate contacts only from low, slow ball joints.
  obj=p[:,toe];floor=float(np.percentile(obj[:,1],5));vel=np.linalg.norm(np.gradient(obj[:,[0,2]],axis=0)*30,axis=-1)
  mask=(obj[:,1]<=floor+.045)&(vel<=.48)
  edges=np.diff(np.r_[False,mask,False].astype(int));out.extend((side,int(lo),int(hi)) for lo,hi in zip(np.where(edges==1)[0],np.where(edges==-1)[0]) if hi-lo>=3)
 return sorted(out)
def lock_contacts(g,ids,pose,windows,reference=None):
 original=fw(g,pose);result=tuple(a.copy() for a in pose);par=parent(g);rows=[];ang=[]
 for side,lo,hi in windows:
  side=('left','right')[side];hip,knee,ank,toe=[ids[side+k] for k in ('UpperLeg','LowerLeg','Foot','Toes')]
  anchor=(original if reference is None else reference)[lo,toe,:3,3].copy()
  for i in range(lo,hi):
   old=original[i];hp,kn,an=[old[j,:3,3] for j in (hip,knee,ank)];foot=ro(old[ank,:3,:3]);goal=anchor-(old[toe,:3,3]-an);K,A,res=limb_plane(hp,kn,an,goal)
   hipW=turn(kn-hp,K-hp)*ro(old[hip,:3,:3]);result[1][i,hip]=(ro(old[par[hip],:3,:3]).inv()*hipW).as_quat()
   kneeBase=hipW*ro(old[hip,:3,:3]).inv()*ro(old[knee,:3,:3]);vec=kneeBase.apply(ro(old[knee,:3,:3]).inv().apply(an-kn));kW=turn(vec,A-K)*kneeBase;result[1][i,knee]=(hipW.inv()*kW).as_quat();result[1][i,ank]=(kW.inv()*foot).as_quat()
   ang.append(res)
  rows.append(dict(side=side,first=lo,endExclusive=hi,anchor=anchor.tolist()))
 final=fw(g,result)
 for r in rows:
  i=ids[r['side']+'Toes'];sl=slice(r['first'],r['endExclusive']);ref=np.array(r['anchor']);r['oldMaxM']=float(np.linalg.norm(original[sl,i,:3,3]-ref,axis=-1).max());r['newMaxM']=float(np.linalg.norm(final[sl,i,:3,3]-ref,axis=-1).max())
 return result,rows,float(max(ang,default=0))
def run(source,target,out):
 if out.exists():raise FileExistsError(out)
 out.mkdir(parents=True)
 s,ac=read_source(source,SRC_SHA);d,_=read_source(target,DST_SHA);si,di=map_ids(s,d);st=fw(s,rest(s))[0];dt=fw(d,rest(d))[0]
 data={n:clip_data(s,ac,n) for n in BANK+HOLD};search_result=search(data,si);(out/'retrieval.json').write_text(json.dumps(search_result,indent=2)+'\n')
 source_lengths=lengths(st,si);target_lengths=lengths(dt,di);ratios={k:target_lengths[k]/v for k,v in source_lengths.items()};results=[];frames=[]
 for name in ('Walk_Loop','Walk_Formal_Loop','Jog_Fwd_Loop','Sprint_Loop','Crouch_Fwd_Loop','Jump_Land','Sitting_Exit'):
  times,src,w=data[name];p,scale=mapped_pose(s,d,si,di,w);windows=contacts(w,si) if name not in ('Sitting_Exit',) else []
  rolls,drift,unreachable=lock_contacts(d,di,p,windows);world=fw(d,rolls);base=fw(d,p);legchain=[(di[side+'UpperLeg'],di[side+'LowerLeg']) for side in ['left','right']]+[(di[side+'LowerLeg'],di[side+'Foot']) for side in ['left','right']]
  boneErr=max(float(np.max(abs(np.linalg.norm(world[:,j,:3,3]-world[:,k,:3,3],axis=-1)-np.linalg.norm(dt[j,:3,3]-dt[k,:3,3])))) for j,k in legchain)
  naive=tuple(a.copy() for a in p)
  for role,node in di.items():naive[1][:,node]=src[1][:,si[role]]
  def axesError(targetWorld):
   errs=[]
   for k in di:
    expect=ro(w[:,si[k],:3,:3])*ro(st[si[k],:3,:3]).inv()*ro(dt[di[k],:3,:3]);errs.extend((expect.inv()*ro(targetWorld[:,di[k],:3,:3])).magnitude().tolist())
   return float(np.rad2deg(max(errs)))
  r=base[:,di['hips'],:3,3];lo,hi=len(times)//4,3*len(times)//4;warped,resid=warp(r,r[hi]+[.15,0,0],lo,hi);plateau=warped-r;incr=np.diff(plateau,axis=0)
  if np.max(abs(incr[:lo]),initial=0)>1e-9 or np.max(abs(incr[hi:]),initial=0)>1e-9 or not np.isclose(resid,.05):raise AssertionError('root warp leaked or double applied')
  warped_pose=tuple(a.copy() for a in p);root_index=di['hips'];par_index=parent(d)[root_index]
  warped_pose[0][:,root_index]+=np.linalg.solve(base[:,par_index,:3,:3],plateau[...,None])[:,:,0]
  corrected,warpdrift,warpClamp=lock_contacts(d,di,warped_pose,windows,reference=base);warpW=fw(d,corrected)
  if np.max(abs(warpW[:,root_index,:3,3]-warped))>1e-7:raise AssertionError('computed root was not applied once to the actual target skeleton')
  results.append(dict(clip=name,frames=len(times),anchors=drift,maxUnreachableMetres=unreachable,sourceToTargetOrientationMaxDegrees=axesError(base),naiveLocalCopyMaxDegrees=axesError(fw(d,naive)),maxLegLengthErrorM=boneErr,rootScale=scale,warp=dict(first=lo,last=hi,requestedM=.15,consumedM=float(np.linalg.norm(np.sum(incr,axis=0))),unfulfilledM=resid,unreachableM=warpClamp,anchors=warpdrift)))
  if name in ('Walk_Formal_Loop','Crouch_Fwd_Loop','Jump_Land'):
   for i in sorted({len(times)//4,len(times)//2}):
    pack=lambda state:{str(j):[state[0][i,j].tolist(),state[1][i,j].tolist()] for j in di.values()}
    frames.append(dict(clip=name,frame=i,time=float(times[i]),root=world[i,di['hips'],:3,3].tolist(),naive=pack(naive),mapped=pack(p),contact=pack(rolls),warp=pack(corrected),warpLandmarks={k:warpW[i,v,:3,3].tolist() for k,v in di.items()},landmarks={k:world[i,v,:3,3].tolist() for k,v in di.items()}))
 # Execute the retrieved entry instead of silently playing the held-out clip used as query.
 for name in HOLD:
  candidates=[v for v in search_result['rows'] if v['query']==name and v['status']=='MATCH']
  if not candidates:continue
  row=candidates[len(candidates)//2];q=row['frame'];i=row['sourceFrame'];t,_,world=data[row['source']];qt,_,qw=data[name]
  pose,_=mapped_pose(s,d,si,di,world[i:i+1]);ref,_=mapped_pose(s,d,si,di,qw[q:q+1]);pW=fw(d,pose)[0];rW=fw(d,ref)[0]
  row['selectedTargetLocal']={str(j):[pose[0][0,j].tolist(),pose[1][0,j].tolist()] for j in di.values()}
  row['selectedWorld']={k:pW[j,:3,3].tolist() for k,j in di.items()};row['referenceWorld']={k:rW[j,:3,3].tolist() for k,j in di.items()}
  root=di['hips'];gaps=[np.linalg.norm((pW[j,:3,3]-pW[root,:3,3])-(rW[j,:3,3]-rW[root,:3,3])) for j in di.values()]
  row['rootRelativeMeanJointGapM']=float(np.mean(gaps));row['rootRelativePeakJointGapM']=float(max(gaps));row['selectedTimeS']=float(t[i]);row['queryTimeS']=float(qt[q])
 (out/'retrieval.json').write_text(json.dumps(search_result,indent=2)+'\n')
 (out/'poses.json').write_text(json.dumps(frames,separators=(',',':'))+'\n')
 report=dict(source=SRC_SHA,target=DST_SHA,bankSize=len(BANK),querySize=len(HOLD),sourceLengthsM=source_lengths,targetLengthsM=target_lengths,segmentScaleRatios=ratios,rows=results,contactCaveat='Low/slow source-toe estimates only, not force plates; clamp unreachable targets and keep residuals.')
 (out/'retarget.json').write_text(json.dumps(report,indent=2)+'\n')
 return report
if __name__=='__main__':
 parse=argparse.ArgumentParser();parse.add_argument('--source',required=True,type=Path);parse.add_argument('--target',required=True,type=Path);parse.add_argument('--out',required=True,type=Path);a=parse.parse_args();report=run(a.source,a.target,a.out);print([(r['clip'],len(r['anchors']),r['naiveLocalCopyMaxDegrees'],r['maxUnreachableMetres']) for r in report['rows']])
