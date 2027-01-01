"""Separate postprocessor experiment on held-out authored clips: predicted rotations vs independent foot-control tracks."""
import argparse,json
from pathlib import Path
import numpy as np
from tools import learned_infill as ai, robot_motion as robot
from tools.foot_control import correct
from tools.learned_motion_case import N,HOLD

def run(asset,weights,out):
    out.mkdir(parents=True,exist_ok=True)
    w=np.load(weights,allow_pickle=False);model=ai.Prior(w['mean'],w['basis'],tuple(w['shape']),float(w['ridge']))
    g,acc=robot.load(asset);seq=robot.sequences(g,acc);rows=[]
    keep=np.ones(model.shape[:2],bool);keep[2:-2,:6]=False
    for name in HOLD:
        ts,pose=seq[name]
        for start in sorted({2,(len(ts)-N)//2,len(ts)-N-2}):
            src=tuple(a[start:start+N] for a in pose);v=src[1][:,robot.JOINTS].copy();v[~keep]=np.nan
            pred=src[1].copy();pred[:,robot.JOINTS]=model.predict(v,keep)
            # Original hidden channels overwritten ABOVE. Only reference/oracle metrics below can see them.
            loose=(src[0],pred,src[2]);outq,events=correct(g,loose,keep)
            hard,_=correct(g,loose,keep,blend_frames=0)
            reference=robot.positions(g,src);record=dict(clip=name,firstFrame=start,solved=sum(e['status']=='SOLVED' for e in events),
                unreachable=sum(e['status']=='CLAMPED' for e in events),abstain=sum(e['status']=='ABSTAIN' for e in events),methods={})
            for method,q in [('raw',pred),('hardIK',hard),('boundaryEasedIK',outq)]:
                xx=robot.positions(g,(src[0],q,src[2]))
                d=np.linalg.norm(xx[:,[59,64]]-xx[:,[3,67]],axis=-1)
                gt=np.linalg.norm(xx[:,[59,64]]-reference[:,[59,64]],axis=-1)
                vel=ai.angles(q[1:,robot.JOINTS],q[:-1,robot.JOINTS])*30
                diff=ai.angles(q[:,robot.JOINTS],src[1][:,robot.JOINTS])[~keep]
                locked=q[:,robot.JOINTS][keep];orig=src[1][:,robot.JOINTS][keep]
                record['methods'][method]=dict(medianControlError=float(np.median(d[2:-2])),maxControlError=float(d[2:-2].max()),
                    medianReferenceAnkleError=float(np.median(gt[2:-2])),meanHiddenAngleDeg=float(diff.mean()),boundaryPeakDegSec=float(vel[[1,-2],:4].max()),
                    lockedMaxAbs=float(np.max(np.abs(locked-orig))))
            if start==2:
                fn=out/(name+'-foot-controls.glb');robot.export(asset,fn,g,acc,name,ts,outq[:,robot.JOINTS],keep,start)
                gg,aa=robot.decode(fn.read_bytes());a=gg['animations'][-1];decoded=robot.sample(gg,aa,a,ts[start:start+N])[1]
                record['exportMaxDeg']=float(ai.angles(decoded[:,robot.JOINTS],outq[:,robot.JOINTS]).max())
                if record['exportMaxDeg']>.01:raise AssertionError('reimport changed corrected pose')
            rows.append(record)
    r=dict(scope='source foot controls remain observed on a different animation hierarchy branch; NOT blind inference of ground contacts; no real physical forces',
           controls='left 3, right 67; predictions address 55/57 and 60/62; endpoints 59/64. World-space units from glTF; near-uniform non-reflected ancestors only.',
           method='two-link geometry, direction-preserving swing, near-boundary smoothstep from predicted pose toward target; local orientation preserved for locked channels',
           rows=rows)
    (out/'report.json').write_text(json.dumps(r,indent=2)+'\n');return r
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True,type=Path);p.add_argument('--weights',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();r=run(a.asset,a.weights,a.out);print([(v['clip'],[round(v['methods'][m]['medianControlError'],5) for m in ['raw','hardIK','boundaryEasedIK']]) for v in r['rows']])
