"""Conservative optional Y-up rigid part/connector landmarks. Not an anatomy predictor for continuous clothing."""
from copy import deepcopy
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def parts(tri):
    t=np.asarray(tri,float)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or not t.size or len(t)>100000 or not np.isfinite(t).all():raise ValueError('finite triangular mesh required')
    lo,hi=t.min((0,1)),t.max((0,1));size=np.linalg.norm(hi-lo)
    if size<1e-10 or np.any(hi-lo<1e-12):raise ValueError('degenerate mesh')
    # Relative epsilon welds coincident seams. Preserve original geometry separately.
    keys=np.rint((t.reshape(-1,3)-lo)/(size*1e-7)).astype(np.int64)
    _,take,ix=np.unique(keys,axis=0,return_index=True,return_inverse=True);vertex=t.reshape(-1,3)[take];f=ix.reshape(-1,3);e=f[:,[0,1,1,2,2,0]].reshape(-1,2)
    n,lab=connected_components(coo_matrix((np.ones(len(e)),e.T),shape=(len(vertex),len(vertex))),directed=False)
    by=lab[f[:,0]];out=[]
    for k in range(n):
        face=t[by==k];v=vertex[lab==k];l,h=v.min(0),v.max(0)
        area=float(np.linalg.norm(np.cross(face[:,1]-face[:,0],face[:,2]-face[:,0]),axis=1).sum()/2)
        out.append(dict(k=k,f=face,v=v,lo=l,hi=h,area=area))
    return out,lo,hi


def nearest_surface(p,tris):
    """Closest surface distance: edge segments plus orthogonal projections inside nondegenerate faces."""
    p=np.asarray(p,float);t=np.asarray(tris,float);a=t[:,0];u=t[:,1]-a;v=t[:,2]-a
    uu=(u*u).sum(1);uv=(u*v).sum(1);vv=(v*v).sum(1);den=uu*vv-uv*uv
    result=[]
    for q in p:
        d=q-a;du=(d*u).sum(1);dv=(d*v).sum(1)
        s=np.divide(vv*du-uv*dv,den,out=np.zeros_like(den),where=den>32*np.finfo(float).eps*uu*vv)
        r=np.divide(uu*dv-uv*du,den,out=np.zeros_like(den),where=den>32*np.finfo(float).eps*uu*vv)
        inside=(den>32*np.finfo(float).eps*uu*vv)&(s>=0)&(r>=0)&(s+r<=1);b=np.inf
        if inside.any():b=float(np.min(np.sum((d[inside]-s[inside,None]*u[inside]-r[inside,None]*v[inside])**2,axis=1)))
        for k in range(3):
            z=t[:,k];edge=t[:,(k+1)%3]-z;ab=np.sum(edge*edge,axis=1)
            frac=np.divide(((q-z)*edge).sum(1),ab,out=np.zeros_like(ab),where=ab>0).clip(0,1)
            b=min(b,float(np.min(np.sum((q-z-frac[:,None]*edge)**2,axis=1))))
        result.append(np.sqrt(b))
    return np.asarray(result)


def refine(tri,rig):
    result=deepcopy(rig);ns={q['id']:q for q in result['nodes']};reason={'status':'UNSUPPORTED','mode':'rigid-part connector; Y-up; geometry and declared named topology only','edited':[]}
    def end(s):reason['reason']=s;return result,reason
    names=('chest','neck','head')
    if not all(x in ns for x in names) or ns['neck']['parent']!='chest' or ns['head']['parent']!='neck':return end('requires declared chest-neck-head topology')
    if any(ns[i]['locked'] for i in ['head','neck']):return end('explicit landmark lock takes priority')
    c,l,h=parts(tri);D=np.linalg.norm(h-l);span=h-l
    def contains(a,p):return (p>=a['lo']-.01*span).all() and (p<=a['hi']+.01*span).all()
    def mass(id):
        pool=[x for x in c if contains(x,np.array(ns[id]['alignedPrior'])) and min((x['hi']-x['lo'])/span)>.12]
        return max(pool,key=lambda x:x['area']) if pool else None
    a,b=mass('chest'),mass('head')
    if a is None or b is None or a['k']==b['k']:return end('no two distinct bulky rigid parts at supplied prior')
    if (a['lo'][1]+a['hi'][1])>=(b['lo'][1]+b['hi'][1]):return end('upper/lower rigid ordering not supported')
    # Seek one separate slender component spanning the upper torso and lower head.
    candidates=[]
    for q in c:
        if q['k'] in [a['k'],b['k']]:continue
        width=(q['hi']-q['lo'])/span;mid=(q['hi']+q['lo'])/2
        if max(width[0],width[2])>.30 or not .012<width[1]<.23:continue
        if abs(mid[0]-ns['neck']['alignedPrior'][0])>.12*span[0]:continue
        windows=[(max(q['lo'][1],m['lo'][1]),min(q['hi'][1],m['hi'][1])) for m in (a,b)]
        if any(y2<=y1 for y1,y2 in windows):continue
        if not all(np.all(np.minimum(q['hi'][[0,2]],m['hi'][[0,2]])>=np.maximum(q['lo'][[0,2]],m['lo'][[0,2]])) for m in (a,b)):continue
        near=[float(nearest_surface(q['v'],m['f']).min())/D for m in (a,b)]
        if max(near)>.06:continue
        y=[(v+w)*.5 for v,w in windows]
        if y[1]-y[0]<.01*span[1]:continue
        pts=[np.array([mid[0],z,mid[2]]) for z in y]
        candidates.append((q,pts,near,windows))
    reason['partCount']=len(c);reason['candidateCount']=len(candidates)
    if len(candidates)!=1:return end('ambiguous connector' if candidates else 'no geometric connector supported nearby')
    q,pts,near,windows=candidates[0]
    for id,p in zip(('neck','head'),pts):
        ns[id]['world']=p.tolist();ns[id]['landmarkMethod']='separate connector overlap bands'
    for n in result['nodes']:
        child=np.array(n['world']);parent=n['parent'];delta=child-np.array(ns[parent]['world']) if parent else child
        if parent and np.linalg.norm(delta)<D*1e-8:return deepcopy(rig),dict(status='UNSUPPORTED',reason='collapsed bone after refinement',edited=[])
        n['localRestTranslation']=delta.tolist()
    from tools.mesh_rig import occupancy
    _,_,origin,step,_,inside=occupancy(tri,result['resolution'])
    def supported(v):
        k=np.rint((v-origin)/step).astype(int);legal=((k>=0)&(k<inside.shape)).all(axis=1)
        return legal&inside[tuple(k.clip(0,np.array(inside.shape)-1).T)]
    for n in result['nodes']:
        p=np.array(n['world']);parent=n['parent'];previous=np.array(ns[parent]['world']) if parent else p
        out=float(1-supported(previous+(p-previous)*np.linspace(0,1,19)[:,None]).mean()) if parent else 0.
        n['boneOutsideFraction']=out
        warns=[w for w in n['warnings'] if w not in ('LOCK_OUTSIDE_OCCUPANCY','LANDMARK_OUTSIDE_OCCUPANCY','SEGMENT_OUTSIDE_OR_DISCONNECTED','PRIOR_TOO_FAR')]
        if not supported(p[None])[0]:warns.append('LOCK_OUTSIDE_OCCUPANCY' if n['locked'] else 'LANDMARK_OUTSIDE_OCCUPANCY')
        if out>.4:warns.append('SEGMENT_OUTSIDE_OR_DISCONNECTED')
        if np.linalg.norm(p-n['alignedPrior'])>.12*D:warns.append('PRIOR_TOO_FAR')
        n['warnings']=warns
    result['decision']='REVIEW' if result['problem'] or any(n['warnings'] for n in result['nodes']) else 'CANDIDATE'
    reason.update(status='REFINED',edited=['neck','head'],nearSurfaceDistancesOverDiagonal=near,contactYIntervals=windows,partAreas=[a['area'],q['area'],b['area']])
    return result,reason
