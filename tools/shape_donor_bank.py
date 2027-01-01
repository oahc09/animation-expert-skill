"""Choose an explicit, previously corrected donor by rest geometry within a user-specified rig family.
No target vertices/weights/semantic bones are used as supervision. Similar shape is evidence, not anatomical certainty.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from tools.calibrated_sections import apply,axes,calibrate,world

def shape(tri,rig):
    t=np.asarray(tri,float);n=world(rig)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or not len(t) or not np.isfinite(t).all():raise ValueError('finite triangular surface required')
    lo=t.min((0,1));hi=t.max((0,1));span=hi-lo;size=axes(n);foot=np.mean([p for k,p in n.items() if k.endswith('Tip')],axis=0)
    if np.any(span<=0) or not np.allclose([lo,hi],rig['worldBounds'],atol=1e-8*np.linalg.norm(span),rtol=0):raise ValueError('surface and rig extent mismatch')
    w=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1);valid=w>0
    if not valid.any():raise ValueError('zero-area surface')
    w=w[valid];p=((t.mean(1)-foot)/size)[valid];v=list(np.log([span[0]/size[1],span[1]/size[1],span[2]/size[1],size[0]/size[1],size[2]/size[1]]))
    for j in range(3):
        # Group equal centroid coordinates before integrating, so triangle enumeration cannot change a quantile.
        x,inv=np.unique(p[:,j],return_inverse=True);mass=np.bincount(inv,weights=w);cdf=np.cumsum(mass)/sum(mass)
        v.extend(np.interp([.05,.25,.5,.75,.95],cdf,x))
    # Reject self-matches even when the mesh is renamed, translated, uniformly scaled or its indices permuted.
    a=np.round((t-lo)/max(span),8);a[a==0]=0
    canonical=sorted(tuple(sorted(tuple(v) for v in f)) for f in a)
    key=hashlib.sha256(np.asarray(canonical,dtype='<f8').tobytes()).hexdigest()
    return dict(descriptor=list(map(float,v)),meshKey=key)
def record(tri,rig,corrections,family,label):
    if not label.strip():raise ValueError('named donor required')
    return {'label':label,**shape(tri,rig),'prior':calibrate(rig,corrections,family)}
def choose(tri,rig,bank,family,pins=None,limit=None):
    if not family.strip() or not bank:raise ValueError('explicit matching family and donor bank required')
    if limit is not None and (not np.isfinite(limit) or limit<=0):raise ValueError('positive finite caller distance required')
    if rig['decision']!='CANDIDATE':return {'decision':'REVIEW','reason':'input geometry was rejected','nodes':[]}
    here=shape(tri,rig);seen=set();keys=set();c=[]
    for d in bank:
        tag=d['label'];finger=d['meshKey'];prior=d['prior'];other=np.asarray(d['descriptor'],float)
        if not tag or tag in seen or finger in keys or other.shape!=(20,) or not np.isfinite(other).all() or prior.get('family')!=family:raise ValueError('duplicate donor, invalid descriptor or mismatching family')
        seen.add(tag);keys.add(finger)
        if finger==here['meshKey']:continue
        c.append((float(np.linalg.norm(other-here['descriptor'])),tag,d))
    c.sort(key=lambda x:(x[0],x[1]))
    if not c or (limit is not None and c[0][0]>limit):return {'decision':'REVIEW','reason':'no distinct donor inside the allowed range','nodes':[]}
    out=apply(rig,c[0][2]['prior'],family,pins);out['donorRanking']=[{'label':k,'distance':q} for q,k,_ in c];out['donorFamily']=family;out['scope']='nearest observed shape in the explicitly selected rig family; not a learned or blind anatomical guarantee'
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['record','propose']);p.add_argument('geometry',type=Path);p.add_argument('rig',type=Path);p.add_argument('data',type=Path,help='known corrected donor points for record; array of authorized donor records for propose');p.add_argument('--family',required=True);p.add_argument('--label');p.add_argument('--pins',type=Path,help='explicit target world-space corrections by stable joint ID');p.add_argument('--max-distance',type=float);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    get=lambda v:json.loads(v.read_bytes())
    if a.action=='record':
        if not a.label or a.max_distance is not None or a.pins:p.error('record requires --label; no distance threshold')
        q=record(get(a.geometry),get(a.rig),get(a.data),a.family,a.label)
    else:q=choose(get(a.geometry),get(a.rig),get(a.data),a.family,pins=get(a.pins) if a.pins else None,limit=a.max_distance)
    with a.out.open('x') as f:json.dump(q,f,indent=2,allow_nan=False);f.write('\n')
    if q.get('decision')=='REVIEW':raise SystemExit(3)
