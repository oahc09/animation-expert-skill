"""Opt-in clothed T-pose geometric prior. Require independent closed limb tracks on both sides.
A mesh may have additional near-centre garment/hair loops; those do not establish core anatomy by themselves.
"""
import numpy as np
from tools.quad_landmarks import slices
from tools.mesh_rig import fit
def locate(t):
    lo=t.min((0,1));hi=t.max((0,1));H=hi[1]-lo[1];diff=hi-lo;mid=(hi[0]+lo[0])/2
    if H<=0 or diff.min()<=0 or not .72<diff[0]/H<1.25:raise ValueError('requires visibly extended bilateral arms')
    def slice_axis(a,level):
        k=(a[:,:,1].min(1)<level)&(a[:,:,1].max(1)>=level)
        return slices(a[k],level) if k.any() else []
    def hor(f):return slice_axis(t,lo[1]+H*f)
    def arm(f,s):
        ar=t[:,:,[1,0,2]];x=mid+s*f*H;b=slice_axis(ar,x)
        can=[(p,a) for p,a in b if .63<(p[0]-lo[1])/H<.89 and .00008<a/H**2<.009]
        if not can:raise ValueError('horizontal arm trace is absent')
        # Do not choose between plausible arm locations at diverging heights (a raised accessory is not a limb).
        c,a=max(can,key=lambda r:r[1])
        if any(d>.25*a and np.linalg.norm(p-c)>.045*H for p,d in can):raise ValueError('multiple incompatible arm tracks')
        return c
    traces={}
    for s in [-1,1]:
        p=np.array([arm(f,s) for f in (.20,.23,.26,.29,.32)])
        if np.ptp(p[:,0])>.045*H or max(np.linalg.norm(np.diff(p,axis=0),axis=1))>.055*H:raise ValueError('arm is not a continuous horizontal T-pose')
        traces[s]=p
    if np.linalg.norm(traces[1].mean(0)-traces[-1].mean(0))>.065*H:raise ValueError('asymmetric upper limbs require review')
    def pair(f):
        b=hor(f);out=[]
        for s in [-1,1]:
            candidates=[(p,a) for p,a in b if .024<s*(p[0]-mid)/H<.13 and .0007<a/H**2<.026]
            if not candidates:return None
            p,a=max(candidates,key=lambda r:r[1])
            if any(d>.26*a and np.linalg.norm(p-c)>.04*H for c,d in candidates):return None
            out.append(p)
        return np.array(out)
    track=[];last=None
    for f in np.arange(.145,.585,.01):
        cur=pair(f)
        if cur is None:break
        if last is not None and np.linalg.norm(cur-last,axis=1).max()>.04*H:break
        track.append((float(f),cur));last=cur
    if not track or not .385<=track[-1][0]<=.555:raise ValueError('not enough separate leg history before merge')
    hip,legs=track[-1];ankle=pair(.065);knee=pair((hip+.065)/2)
    if ankle is None or knee is None:raise ValueError('missing ankle or knee')
    sy=np.mean([x[:,0].mean() for x in traces.values()]);sz=np.mean([x[:,1].mean() for x in traces.values()]);shoulder=(sy-lo[1])/H
    # A narrower single body contour ought to appear near the midline above the shoulder. Reject an unobserved neck.
    neckB=[]
    for f in np.arange(shoulder+.006,min(.91,shoulder+.075),.005):
        b=[(p,a) for p,a in hor(f) if abs(p[0]-mid)<.018*H and abs(p[1]-sz)<.045*H and .0009<a/H**2<.007]
        if b:neckB.append((f,*max(b,key=lambda r:r[1])))
    if len(neckB)<2:raise ValueError('no narrow central neck history')
    neckY,neck,_=min(neckB,key=lambda z:z[2]);pts=[];markers={}
    def add(name,parent,x,y,z):
        p=np.array([x,lo[1]+H*y,z]);pts.append({'id':name,'parent':parent,'normalized':((p-lo)/diff).tolist()});markers[name]=p.tolist()
    tz=legs[:,1].mean();add('body',None,mid,hip+.028,tz);add('chest','body',mid,shoulder-.053,sz);add('neck','chest',mid,neckY-.012,neck[1]);add('head','neck',mid,neckY+.016,neck[1])
    for j,(s,k) in enumerate([(-1,'minus'),(1,'plus')]):
        add(k+'Hip','body',legs[j,0],hip,legs[j,1]);add(k+'Knee',k+'Hip',knee[j,0],(hip+.065)/2,knee[j,1]);add(k+'Ankle',k+'Knee',ankle[j,0],.065,ankle[j,1])
        upper=arm(.11,s);add(k+'Arm','chest',mid+s*.09*H,shoulder,upper[1]);x=.23;el=arm(x,s);add(k+'Elbow',k+'Arm',mid+s*x*H,(el[0]-lo[1])/H,el[1])
    return pts,{'legContinuityHeight':hip,'shoulderHeight':shoulder,'neckBandHeight':float(neckY),'measuredSeedWorld':markers}
def predict(tri,res=48,pins=None):
    t=np.asarray(tri,float)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or not len(t) or not np.isfinite(t).all():raise ValueError('finite triangle soup expected')
    try:r,d=locate(t)
    except ValueError as e:return dict(decision='REVIEW',reason=str(e),nodes=[],worldBounds=[t.min((0,1)).tolist(),t.max((0,1)).tolist()])
    result=fit(t,r,res,pins=pins);result['horizontalTrace']=d;return result
