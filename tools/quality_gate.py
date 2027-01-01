"""Diagnose aligned signals, preserve labels outside the inputs, fail closed on missing data.
Numbers here are host fixture thresholds, not universal perception requirements.
"""
import argparse
import json,math
from pathlib import Path
import numpy as np

KINDS=('position','velocity','acceleration','jerk','luminance','smoothness','foot-slip','signed-area','distortion','contact','loop-seam','perceptual')
THRESH=(.75,3.,8.,20.,.08,6.,.012,.18,.16,.03,.05,.10)
CAUSE=('pose','time','time','time','compositor','curve','contact','deformer','deformer','contact','time','compositor')
def ssim(a,b):
    # Fixed data range [0,1], 7x7 valid sliding windows; no padded edge average.
    def windows(v):return np.lib.stride_tricks.sliding_window_view(v,(7,7))
    A,B=windows(a),windows(b);ma,mb=A.mean(axis=(-1,-2)),B.mean(axis=(-1,-2))
    va=A.var(axis=(-1,-2));vb=B.var(axis=(-1,-2));cov=(A*B).mean(axis=(-1,-2))-ma*mb
    return float(np.mean((2*ma*mb+.01**2)*(2*cov+.03**2)/((ma*ma+mb*mb+.01**2)*(va+vb+.03**2))))
def fixture():
    t=np.arange(81)*.02;x=np.sin(2*np.pi*t*.5);x[25:33]=x[25] # authored anticipation hold
    yv=np.arange(16)[:,None];xv=np.arange(16)[None,:];images=np.array([.1+.7*((xv+yv+i//6)%16)/16 for i in range(len(t))])
    joints=np.array([[[0,0],[1,0],[0,1]] for _ in t],float)
    # Independent baked and direct geometry signatures; changes to cache owner alone don't imply corrupt geometry.
    return dict(t=t,x=x,luma=images,feet=np.zeros((len(t),2)),stance=np.ones(len(t),bool),
                mesh=joints,ground=np.zeros(len(t)),expectedPhase=np.arange(len(t))%20,phase=np.arange(len(t))%20,
                cache=np.zeros(len(t)),direct=x.copy(),display=x.copy())
def metrics(ref,cur):
    t=np.array(cur['t'])
    if not np.array_equal(t,ref['t']) or np.any(np.diff(t)<=0):raise ValueError('align timestamps or report unknown')
    N=len(t);res=np.zeros((N,len(KINDS)));dx=cur['x']-ref['x'];res[:,0]=np.abs(dx)
    # Backwards finite derivatives attributed to the latest sample in their support.
    diff=dx
    for n in (1,2,3):
        diff=np.diff(diff)/(t[n:]-t[:-n]);res[n:,n]=math.factorial(n)*np.abs(diff)
    res[:,4]=np.abs(cur['luma'].mean((1,2))-ref['luma'].mean((1,2)))
    res[1:-1,5]=2*np.abs(np.diff(np.diff(dx)/np.diff(t)))/(t[2:]-t[:-2])
    stance=ref['stance'] & cur['stance'];res[1:,6]=np.where(stance[1:]&stance[:-1],np.linalg.norm(np.diff(cur['feet'],axis=0)-np.diff(ref['feet'],axis=0),axis=1),0)
    def geom(m):
        u=m[:,1]-m[:,0];v=m[:,2]-m[:,0];a=(u[:,0]*v[:,1]-u[:,1]*v[:,0])*.5
        return a,np.linalg.svd(np.stack([u,v],axis=2),compute_uv=False)
    a,sv=geom(cur['mesh']);b,base=geom(ref['mesh']);res[:,7]=np.abs(a-b);res[:,8]=np.max(np.abs(sv-base),axis=1)
    res[:,9]=np.maximum(0.,-cur['ground']);res[:,10]=np.abs(cur['phase']-ref['expectedPhase'])/20
    res[:,11]=[max(0,1-ssim(a,b)) for a,b in zip(ref['luma'],cur['luma'])]
    if not np.all(np.isfinite(res)):raise ValueError('nonfinite observation')
    return res
def diagnose(ref,cur):
    v=metrics(ref,cur);threshold=np.asarray(THRESH);events=[]
    for k,name in enumerate(KINDS):
        ids=np.flatnonzero(v[:,k]>threshold[k])
        if len(ids):events.append(dict(metric=name,first=int(ids[0]),peak=float(v[:,k].max()),layer=CAUSE[k]))
    mismatches=np.flatnonzero(np.abs(cur['display']-cur['direct'])>1e-7)
    if len(mismatches):
        k=int(mismatches[0]);events.append(dict(metric='cached-vs-uncached',first=k,peak=float(abs(cur['display'][k]-cur['direct'][k])),layer='cache-or-downstream'))
    events.sort(key=lambda s:(s['first'],s['metric']))
    return events
def inject(ref,kind,at):
    q={k:v.copy() for k,v in ref.items()}
    if kind in ('position','velocity','acceleration','jerk','smoothness'):q['x'][at]+=1.15
    elif kind=='luminance':q['luma'][at]=np.clip(q['luma'][at]+.15,0,1)
    elif kind=='perceptual':q['luma'][at]=np.flip(q['luma'][at],axis=1)
    elif kind=='foot-slip':q['feet'][at,0]+=.08
    elif kind in ('signed-area','distortion'):q['mesh'][at,2,1]*=-1.4
    elif kind=='contact':q['ground'][at]=-.12
    elif kind=='loop-seam':q['phase'][at]+=4
    elif kind=='cached-vs-uncached':q['display'][at]=q['direct'][at]+.9;q['cache'][at]=42
    else:raise ValueError(kind)
    return q
def run(out):
    from tools.reference_edit import fit
    ref=fixture();assert not diagnose(ref,ref);log=[]
    for i,name in enumerate((*KINDS,'cached-vs-uncached')):
        frame=12+3*i;bad=inject(ref,name,frame);found=diagnose(ref,bad);row=next(x for x in found if x['metric']==name)
        assert abs(row['first']-frame)<=1,(name,row,frame)
        log.append(dict(injection=name,frame=frame,result=found))
    ambiguous=inject(ref,'cached-vs-uncached',24);ambiguous['x'][24]+=.8
    both=diagnose(ref,ambiguous);assert len({e['layer'] for e in both})>1
    # Confirm cache involvement only when rerunning the same input without the cache clears the discrepancy.
    cache=inject(ref,'cached-vs-uncached',24);cache['display']=cache['direct'].copy();assert not diagnose(ref,cache)
    tr=[dict(atUs=i*20000,xy=[4*i,0]) for i in range(61)];gate=fit(tr,.9,170);assert gate['accepted']
    noisy=[dict(r,xy=[r['xy'][0]*(.4 if r['atUs']<900000 else 1),0]) for r in tr];roll=fit(noisy,.9,200);assert not roll['accepted'] and roll['selected']==200
    controls=dict(identical=ssim(ref['luma'][0],ref['luma'][0]),authoredAnticipation='compared with same reference; not scored as defect',ambiguous='competing causes; need independent controlled replay')
    out.mkdir(parents=True,exist_ok=True);(out/'quality.json').write_text(json.dumps(dict(controls=controls,tests=log,predeclaredThresholds=dict(zip(KINDS,THRESH)),cacheBypass='fault clears',tuning=gate,rollback=roll,
        sourceRoutes={'curve/time':'D16a/D16b pixel SSIM and timestamp alignment; inspect input stamps before tuning','cache':'R09 + SK14 direct vs cached output; confirm via cache bypass, not cache identity alone','fit':'D16c/D16d residual scaling, bounds and holdout'},limits='Authored injection/control set; not independent blind acceptance; artistic judgment not automated'),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);run(p.parse_args().out)
