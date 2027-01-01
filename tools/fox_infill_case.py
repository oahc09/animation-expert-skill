"""Independent four-legged actor; leave one complete authored clip out of fitting.
Ground support can start from observed boundary pairs only. Hidden reference channels are scoring only."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools import learned_infill as ai,robot_motion as rm
from tools.fox_motion import Fox,CHAINS,JOINTS,SHA,REF
from tools.foot_control import local_swing,swing,target_knee
from tools.support_contacts import infer
from tools.infill_selection import select
from tools.infill_boundary import match,max_boundary_jump
N=13
def timing_velocity(fx,ts,source,keep):
 # In-place animation has no ground-relative travel track: infer a constant Z scene motion from
 # LOW, consecutive OBSERVED feet only, never from twist/speed of the unavailable true gap.
 real=fx.feet(rm.matrices(fx.g,source));idx=np.flatnonzero(keep[:-1]&keep[1:]);c=[]
 for i in idx:
  both=np.maximum(real[i,:,1],real[i+1,:,1])<.035*fx.h
  c.extend((-(real[i+1,both,2]-real[i,both,2])/(ts[i+1]-ts[i])).tolist())
 return float(np.median(c)) if len(c)>=3 else 0.,len(c)
def process(fx,pose,lock,drift):
 p,q0,s=pose;q=q0.copy();m=rm.matrices(fx.g,pose);feet=fx.feet(m)+drift[:,None,:]
 parents={c:n for n,node in enumerate(fx.g['nodes']) for c in node.get('children',[])}
 labels=[];goals={}
 for leg,(hip,knee,tip) in enumerate(CHAINS):
  mask=lock[:,2*leg]|lock[:,2*leg+1]
  anchors,why=infer(feet[:,leg],mask,body_height=fx.h,plane_y=0)
  fixed=np.flatnonzero(mask)
  for i,a in anchors.items():
   mix=min(1.,min(abs(fixed-i))/2);mix=mix*mix*(3-2*mix)
   def get():return rm.matrices(fx.g,(p[i:i+1],q[i:i+1],s[i:i+1]))[0]
   mat=get();h,k=mat[[hip,knee],:3,3];foot=(mat[tip]@fx.sole[tip])[:3]
   goal=foot+mix*(a-drift[i]-foot);orig=q[i,[hip,knee]].copy()
   try:
    pole=k+np.array([0.,0.,.15*fx.h]);newK,newTip,clamped=target_knee(h,k,foot,goal,pole)
    q[i,hip]=local_swing(mat[parents[hip]],q[i,hip],swing(k-h,newK-h))
    mat=get();k=mat[knee,:3,3];foot=(mat[tip]@fx.sole[tip])[:3]
    q[i,knee]=local_swing(mat[hip],q[i,knee],swing(foot-k,newTip-k))
    goals[i,leg]=a;why[i]='clamped' if clamped else 'solved'
   except ValueError as exc:q[i,[hip,knee]]=orig;why[i]='abstain: '+str(exc)
  labels.append({int(i):w for i,w in why.items()})
 if not np.array_equal(q[:,JOINTS][lock],q0[:,JOINTS][lock]):raise AssertionError('edited frozen key')
 return q,goals,labels
def run(path,out):
 if out.exists():raise FileExistsError(out)
 out.mkdir(parents=True);fx=Fox(path);rows=[];pics=[];lock=np.ones((N,8),bool);lock[4:9]=False
 for name,(ts,full) in fx.sequences.items():
  training=[k for k in fx.sequences if k!=name]
  library=np.asarray([pose[1][i:i+N,JOINTS] for k,(_,pose) in fx.sequences.items() if k in training for i in range(len(pose[1])-N+1)])
  model=ai.fit(library,rank=12);wfile=out/(name+'-prior.npz');np.savez(wfile,mean=model.mean,basis=model.basis,shape=model.shape,ridge=model.ridge)
  for ix,start in enumerate(sorted({0,(len(ts)-N)//2,len(ts)-N})):
   val=tuple(x[start:start+N].copy() for x in full);windowT=ts[start:start+N]
   visible=val[1][:,JOINTS].copy();visible[~lock]=np.nan
   choice,recommended,scores,probes=select(visible,lock,model,library)
   # Poison every hidden quaternion. Neither selection nor output may change.
   poison=visible.copy();poison[~lock]=[.5,-.5,.5,-.5];c2,r2,s2,p2=select(poison,lock,model,library)
   if c2!=choice or s2!=scores or p2!=probes or not np.array_equal(recommended,r2):raise AssertionError('hidden-key leakage in selection')
   raw=model.predict(visible,lock);modelPose=val[1].copy();modelPose[:,JOINTS]=raw
   # Never hand the estimator original missing transforms: computed on observed source frames only.
   valid=np.ones(len(ts),bool);valid[start:start+N]=lock.all(axis=1)
   observed=tuple(x.copy() for x in full);observed[1][~valid[:,None]&np.isin(np.arange(observed[1].shape[1]),JOINTS)[None,:]]=[0,0,0,1]
   vel,nvel=timing_velocity(fx,ts,observed,valid);drift=np.c_[np.zeros(N),np.zeros(N),(windowT-windowT[0])*vel]
   candidate,targets,why=process(fx,(val[0],modelPose,val[2]),lock,drift)
   blended=match(candidate[:,JOINTS],lock);gtmat=rm.matrices(fx.g,val);gtfeet=fx.feet(gtmat)+drift[:,None];row={'clip':name,'start':start,'chosenMethod':choice,'proxyFrames':probes,'proxyDegrees':scores,'poisonedHiddenOutputIdentical':True,'trainingOnly':training,'trainingWindows':len(library),'rank':len(model.basis),'observedTravelSamples':nvel,'inferredTravelUnitsPerSec':vel,'acceptedFootFrames':len(targets),'possibleHiddenFootFrames':20,'reasonsByLeg':why,'methods':{}}
   for method,part in [('spline',ai.spline(visible,lock)),('nearest',ai.nearest(visible,lock,library)),('conditional',raw),('inferredContactIK',candidate[:,JOINTS]),('modelIKBoundary',blended),('recommended',recommended)]:
    q=val[1].copy();q[:,JOINTS]=part;mat=rm.matrices(fx.g,(val[0],q,val[2]));feet=fx.feet(mat)+drift[:,None];errors=np.linalg.norm(feet-gtfeet,axis=-1)/fx.h
    e=[np.linalg.norm(feet[i,j]-anchor)/fx.h for (i,j),anchor in targets.items()]
    row['methods'][method]={'boundarySpatialJumpDegSec':max_boundary_jump(q[:,JOINTS],lock,30),'meanMissingAngleDeg':float(ai.angles(q[:,JOINTS],val[1][:,JOINTS])[~lock].mean()),'meanMissingSoleErrorRelativeToHeight':float(errors[~lock.all(axis=1)].mean()),'boundaryPeakDegPerSec':float((ai.angles(q[1:,JOINTS],q[:-1,JOINTS])[[3,8]]*30).max()),'lockedMaxAbs':float(np.abs(q[:,JOINTS][lock]-visible[lock]).max()),'sameAcceptedTargetsMeanResidualOverHeight':float(np.mean(e)) if e else None}
    pairs=[(i,j) for i,j in targets if (i-1,j) in targets]
    slide=[np.linalg.norm((feet[i,j]-feet[i-1,j])[[0,2]])*30/fx.h for i,j in pairs]
    m=row['methods'][method];m['supportPairs']=len(pairs);m['horizontalSupportSpeedMeanHeightsPerSec']=float(np.mean(slide)) if slide else None
    if row['methods'][method]['lockedMaxAbs']!=0:raise AssertionError('locked keys changed')
   if ix==1:
    outglb=out/(name+'-editable.glb');rm.export(fx.asset,outglb,fx.g,fx.samples,name,ts,recommended,lock,start,joints=JOINTS,edit_name='__safe_gap')
    edit={'sourceSHA256':SHA,'sourceClip':name,'suffix':'__safe_gap','chosenMethod':choice,'startFrame':start,'rateHz':30,'joints':JOINTS,'keep':lock.tolist(),'rotationsXYZW':recommended.tolist(),'changes':'rotation estimates for five missing keys on eight limb nodes; other source keys remain immutable','credit':'Fox: PixelMannen (CC0), animation and rig by tomkranis, glTF conversion AsoboStudio and scurest (CC BY 4.0).','license':'https://creativecommons.org/licenses/by/4.0/','original':'https://github.com/KhronosGroup/glTF-Sample-Assets/tree/'+REF+'/Models/Fox'}
    (out/(name+'-edit.json')).write_text(json.dumps(edit,separators=(',',':'))+'\n')
    modelglb=out/(name+'-model-edit.glb');rm.export(fx.asset,modelglb,fx.g,fx.samples,name,ts,blended,lock,start,joints=JOINTS,edit_name='__model_support')
    modelpatch={**edit,'suffix':'__model_support','chosenMethod':'conditional + support-aware IK + boundary inertia (not the default)','rotationsXYZW':blended.tolist()}
    (out/(name+'-model-edit.json')).write_text(json.dumps(modelpatch,separators=(',',':'))+'\n')
    gm,am=rm.decode(modelglb.read_bytes());actual=rm.sample(gm,am,gm['animations'][-1],windowT)[1]
    row['modelExportMaxAngleDeg']=float(ai.angles(actual[:,JOINTS],blended).max())
    if row['modelExportMaxAngleDeg']>.01:raise AssertionError('model edit reimport divergence')
    gg,aa=rm.decode(outglb.read_bytes());returned=rm.sample(gg,aa,gg['animations'][-1],windowT)[1];row['exportMaxAngleDeg']=float(ai.angles(returned[:,JOINTS],recommended).max())
    if row['exportMaxAngleDeg']>.01:raise AssertionError('edited clip reimport divergence')
    for i in (4,6,8):
     rawmat=rm.matrices(fx.g,(val[0],modelPose,val[2]));endmat=rm.matrices(fx.g,(val[0],candidate,val[2]));pics.append((name,i,[fx.image(mm[i]) for mm in (gtmat,rawmat,endmat)]))
   rows.append(row)
 report={'sourceSHA256':SHA,'fixedUpstream':REF,'credits':'Fox model: PixelMannen; rig and animation: tomkranis; glTF: AsoboStudio and scurest. Derived measurements and reduced previews; see accompanying credits.',
 'sourceBodyHeight':fx.h,'soleProxyVertexCounts':{str(k):len(v) for k,v in fx.soleIds.items()},'rows':rows,'boundaries':['all eight edited leg rotations masked during the gap; other authored nodes/root and external assumed flat plane remain observed','no foot-control track; low-speed boundary estimator supports/abstains without true gap keys','no pressure labels, no surveyed moving ground, no cross-rig pretrained model; the same algorithm is fit independently on this second actor']}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 sheet=Image.new('RGB',(3*220,9*168),(23,37,46));d=ImageDraw.Draw(sheet)
 for j,(name,ti,frames) in enumerate(pics):
  for k,img in enumerate(frames):
   sheet.paste(Image.fromarray(img),(220*k,168*j+18));d.text((220*k+2,168*j+2),f'{name} +{ti} '+['held-out original','model','support-aware'][k],fill='white')
 sheet.save(out/'poses.webp',lossless=True);return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=run(a.asset,a.out);print([(x['clip'],x['start'],x['acceptedFootFrames']) for x in r['rows']])
