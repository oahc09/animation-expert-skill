"""Train on 12 distinct original clips, evaluate only two withheld clips. No downloaded executable code."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools import learned_infill as ai
from tools import robot_motion as robot

N=13;HOLD=('Walking','WalkJump');ROOT=Path(__file__).resolve().parents[1]
BONES=[(2,6),(6,8),(8,9),(9,10),(10,11),(11,12),(12,14),(10,15),(15,17),(17,19),(19,20),
       (10,35),(35,37),(37,39),(39,40),(6,55),(55,57),(57,59),(6,60),(60,62),(62,64)]
def run(source,out):
    out.mkdir(parents=True,exist_ok=True)
    g,acc=robot.load(source);seq=robot.sequences(g,acc);windows=[];training={}
    for name,(times,pose) in seq.items():
        if name in HOLD:continue
        training[name]=0
        for start in range(0,len(times)-N+1,2):
            w=pose[1][start:start+N,robot.JOINTS]
            if np.max(ai.angles(w[0],w))<2:continue
            windows.append(w);training[name]+=1
    windows=np.array(windows);model=ai.fit(windows)
    np.savez_compressed(out/'motion-prior.npz',mean=model.mean,basis=model.basis,shape=model.shape,ridge=model.ridge)
    keep=np.ones(model.shape[:2],bool);keep[2:-2,:6]=False
    rows=[];first={};locked=0.;scrambled=windows[:,np.random.default_rng(42).permutation(N)];wrong=ai.fit(scrambled)
    for name in HOLD:
        ts,pose=seq[name]
        for start in sorted({2,(len(ts)-N)//2,len(ts)-N-2}):
            target=pose[1][start:start+N,robot.JOINTS];observed=target.copy();observed[~keep]=np.nan
            predictions={'spline':ai.spline(observed,keep),'motionLibrary':ai.nearest(observed,keep,windows),
                         'trainedConditional':model.predict(observed,keep),'scrambledTraining':wrong.predict(observed,keep)}
            truth=robot.positions(g,tuple(p[start:start+N] for p in pose))
            record=dict(clip=name,firstFrame=start,unknownRotationKeys=int((~keep).sum()),metrics={})
            for method,q in predictions.items():
                rot=pose[1][start:start+N].copy();rot[:,robot.JOINTS]=q
                xyz=robot.positions(g,(pose[0][start:start+N],rot,pose[2][start:start+N]))
                delta=ai.angles(q,target)[~keep];lock=float(np.max(np.abs(q[keep]-observed[keep])));locked=max(locked,lock)
                speeds=ai.angles(q[1:],q[:-1])*30
                # Label support against held-out source for *scoring only*, not as input or IK target.
                feet=truth[:,[59,64]];fxz=feet[:,:,[0,2]];minimum=np.min(feet[:,:,1]);calib=np.ptp(truth[:,:,1])
                contact=(feet[:-1,:,1]<minimum+.10*calib)&(np.linalg.norm(np.diff(fxz,axis=0),axis=-1)<.045*calib)
                actual=xyz[:,[59,64]][:,:,[0,2]]
                record['metrics'][method]=dict(meanDeg=float(delta.mean()),p95Deg=float(np.quantile(delta,.95)),maxDeg=float(delta.max()),
                    lockedMaxAbs=lock,peakAngularSpeedDegSec=float(speeds.max()),ankleP95SceneUnits=float(np.quantile(np.linalg.norm(xyz[:,[59,64]]-feet,axis=-1),.95)),
                    ankleContactPairs=int(contact.sum()),ankleContactMotionSceneUnits=(float(np.linalg.norm(np.diff(actual,axis=0),axis=-1)[contact].mean()) if contact.any() else None))
                if name==HOLD[0] and start==2:first[method]=xyz
                if method=='trainedConditional' and start==2:
                    dest=out/(name+'-editable.glb');anim=robot.export(source,dest,g,acc,name,ts,q,keep,start)
                    # Reparse exported bytes, not the in-memory animation. Check at original and off-grid timestamps.
                    exported,ea=robot.decode(dest.read_bytes());track=next(a for a in exported['animations'] if a['name']==anim)
                    rep=robot.sample(exported,ea,track,ts[start:start+N])[1][:,robot.JOINTS]
                    if ai.angles(rep,q).max()>.01:raise ValueError('export altered edited quaternions')
                    original=next(a for a in g['animations'] if a['name']==name)
                    fine=np.linspace(0,ts[-1],301);fine=fine[(fine<ts[start+1]-1e-6)|(fine>ts[start+N-2]+1e-6)]
                    a0=robot.sample(g,acc,original,fine)[1];a1=robot.sample(exported,ea,track,fine)[1]
                    before_after=float(ai.angles(a0,a1).max())
                    if before_after>.010:raise ValueError('edit changed locked outside interval')
                    patch=dict(glTFSourceSHA256=robot.SHA,baseClip=name,name=anim,timeUnit='seconds',rotationOrder='xyzw',
                        note='Replaces these local rotation samples inside the stated interval; all other channels and exterior source keys are preserved by the GLB exporter.',
                        channels=[dict(node=node,name=g['nodes'][node]['name'],times=ts[start+1:start+N-1].round(9).tolist(),
                                       values=q[1:-1,j].round(9).tolist()) for j,node in enumerate(robot.JOINTS) if (~keep[:,j]).any()])
                    (out/(name+'-keys.json')).write_text(json.dumps(patch,separators=(',',':'))+'\n')
                    record['export']=dict(name=anim,bytes=dest.stat().st_size,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),outsideGridSamples=len(fine),outsideMaxDeg=before_after)
            if name==HOLD[0] and start==2:first['original']=truth
            rows.append(record)
    canvas=Image.new('RGB',(800,4*170),'#102031');pen=ImageDraw.Draw(canvas)
    for row,method in enumerate(('original','spline','motionLibrary','trainedConditional')):
        for col,f in enumerate((1,3,6,9,11)):
            proj=first[method][f];xy=np.column_stack((.75*proj[:,0]+.52*proj[:,2],-proj[:,1]))
            scale=31;xy=(xy-xy[6])*scale+[80+160*col,103+row*170]
            for i,j in BONES:pen.line([tuple(xy[i]),tuple(xy[j])],fill='#43e2d0' if method=='trainedConditional' else '#ccdff0',width=3)
            root=xy[12];top=xy[14];mid=(root+top)/2;hh=max(4,abs(root[1]-top[1])/2)
            pen.ellipse([mid[0]-hh*.59,mid[1]-hh,mid[0]+hh*.59,mid[1]+hh],outline='#ffbd64',width=2)
            for ix in (17,19,37,39,55,57,60,62):
                x,y=xy[ix];pen.ellipse((x-2,y-2,x+2,y+2),fill='#91c7ea')
            if row==0:pen.text((col*160+4,5),f'Frame {f+2}',fill='white')
        pen.text((5,150+row*170),method,fill='#ffc675')
    canvas.save(out/'comparison.png')
    result=dict(asset='Quaternius RobotExpressive; CC0 1.0; glTF conversion Don McCurdy',license=robot.ROOT+'/README.md',source=robot.ROOT+'/RobotExpressive.glb',
        inputSHA256=robot.SHA,trainWindows=len(windows),trainClips=training,heldOut=list(HOLD),joints=robot.JOINTS,fps=30,
        frame='glTF local xyzw; fixed rest-armature; positions in source scene units',rank=len(model.basis),ridge=model.ridge,
        generated='trained conditional principal-component reconstruction; observed mask True is immutable; posterior mean, no text/diffusion or external model inference',
        errors='motion completion on withheld clips of the same artist/rig, not generalization to a new actor; ankle endpoint proxy, not physical contact; pixel interpolation and contact IK are separate',
        lockedMaxAbs=locked,rows=rows)
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    return result
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--asset',required=True,type=Path);parser.add_argument('--out',required=True,type=Path)
    o=parser.parse_args();r=run(o.asset,o.out);print(json.dumps({'windows':r['trainWindows'],'rows':[(c['clip'],{m:round(v['meanDeg'],2) for m,v in c['metrics'].items()}) for c in r['rows']]}))
