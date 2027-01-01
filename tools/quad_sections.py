"""Four-leg geometry only. Estimate joints from persistent limb sections and the trunk's own thickness.
Assumes four individually visible planted feet, canonical Y up and forward +Z; refuses obstructed inputs.
"""
import numpy as np
from tools.quad_landmarks import infer,slices

def vertical_hits(tri,x,z):
    tx=tri[:,:,[0,2]];e1=tx[:,1]-tx[:,0];e2=tx[:,2]-tx[:,0];d=np.array([x,z])-tx[:,0]
    cross=lambda a,b:a[:,0]*b[:,1]-a[:,1]*b[:,0]
    det=cross(e1,e2);ok=abs(det)>1e-12
    u=cross(d,e2)/np.where(ok,det,1.);v=cross(e1,d)/np.where(ok,det,1.)
    sel=ok&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)
    yy=(1-u-v)*tri[:,0,1]+u*tri[:,1,1]+v*tri[:,2,1]
    return np.unique(np.round(yy[sel],7))

def stable_supports(tri):
    # Preserve the strict single-contour result unless a single height has a tiny, nearby secondary part.
    base=infer(tri)
    if base['decision']=='CANDIDATE':return base
    lo=tri.min((0,1));hi=tri.max((0,1));h=hi[1]-lo[1]
    bands=[slices(tri,lo[1]+h*y) for y in (.025,.048,.072,.095)]
    if sum(len(b)==4 for b in bands)!=3:return base
    clean=[];extra=None
    def ordered(v):
        rings=sorted(v,key=lambda r:r[0][1]);return sorted(rings[:2],key=lambda r:r[0][0])+sorted(rings[2:],key=lambda r:r[0][0])
    for band in bands:
        if len(band)==4:clean.append(ordered(band))
        else:extra=band
    if not 5<=len(extra)<=6:return base
    center=np.median([[x[0] for x in b] for b in clean],axis=0);largest=sorted(extra,key=lambda r:-r[1]);major=ordered(largest[:4]);minor=largest[4:]
    if any(a>.15*min(v[1] for v in major) or np.linalg.norm(center-c,axis=1).min()>.06*h for c,a in minor):return base
    rows=clean+[major];pts=np.array([[x[0] for x in b] for b in rows]);a=np.array([[x[1] for x in b] for b in rows])
    if (a.min(1)<.08*a.max(1)).any() or np.linalg.norm(pts-center[None],axis=2).max()>.09*h:return base
    if min(center[2:,1])-max(center[:2,1])<.18*h or min(center[1,0]-center[0,0],center[3,0]-center[2,0])<.06*h:return base
    mid=np.median(pts,axis=0);return dict(decision='CANDIDATE',reason='three exact four-foot heights plus one matching height with transient adjacent small contours',landmarks={k:[p[0],lo[1]+.055*h,p[1]] for k,p in zip(('hindMinus','hindPlus','foreMinus','forePlus'),mid)})

def predict(tri,*,support_detector=stable_supports):
    tri=np.asarray(tri,float);lo=tri.min((0,1));hi=tri.max((0,1));span=hi-lo;roi=support_detector(tri)
    def reject(why):return dict(decision='REVIEW',reason=why,nodes=[],worldBounds=[lo.tolist(),hi.tolist()])
    if roi['decision']!='CANDIDATE':return reject(roi['reason'])
    feet={k:np.asarray(v) for k,v in roi['landmarks'].items()};groups={k:[] for k in feet}
    for y in np.linspace(lo[1]+.10*span[1],lo[1]+.78*span[1],37):
        rings=slices(tri,y)
        for k,seq in groups.items():
            if seq and seq[-1] is None:continue
            old=seq[-1][[0,2]] if seq else feet[k][[0,2]]
            sign=np.sign(feet[k][0]-np.median([v[0] for v in feet.values()]))
            midx=np.median([v[0] for v in feet.values()])
            candidates=[c for c,area in rings if sign*(c[0]-midx)> .12*abs(feet[k][0]-midx) and np.linalg.norm(c-old)<.11*span[1]]
            if not candidates:seq.append(None);continue
            q=min(candidates,key=lambda a:np.linalg.norm(a-old))
            seq.append(np.array([q[0],y,q[1]]))
    usable={k:np.asarray([v for v in seq if v is not None]) for k,seq in groups.items()}
    if min(map(len,usable.values()))<4:return reject('leg lost before enough vertical support slices')
    centerX=np.median([p[0] for p in feet.values()]);tops={};bykey={}
    def core(z,min_y):
        bands=[]
        # Offset samples avoid tangencies/on-edge degeneracy at the symmetry plane.
        for dx in (-.09,-.03,.03,.09):
            hits=vertical_hits(tri,centerX+dx*span[0],z)
            if len(hits)%2:continue
            for a,b in zip(hits[::2],hits[1::2]):
                if b>=min_y and b-a>.09*span[1]:bands.append((a,b))
        if not bands:return None
        a,b=np.median(bands,axis=0);return float((a+b)*.5)
    for k,seq in usable.items():
        foot=feet[k];last=seq[-1];z=.5*(last[2]+foot[2])
        y=core(z,last[1])
        if y is None or y<=last[1]:return reject('no measurable trunk over this foot')
        upper=np.array([np.median(seq[:,0]),y,z]);bykey[k]=upper
        bendY=foot[1]+.55*(y-foot[1]);ix=np.argsort(abs(seq[:,1]-bendY))[:2]
        # interpolate on the actual limb section; not a fixed offset along the global bounding box.
        q=seq[ix].mean(0);q[1]=bendY
        tops[k]=(upper,q,foot)
    hz=np.mean([bykey[k][2] for k in tops if k.startswith('hind')]);fz=np.mean([bykey[k][2] for k in tops if k.startswith('fore')])
    ns=[]
    def append(k,parent,p):
        p=np.asarray(p,float);base=next((np.asarray(n['world']) for n in ns if n['id']==parent),np.zeros(3));ns.append(dict(id=k,parent=parent,world=p.tolist(),localRestTranslation=(p-base).tolist()))
    for key,f,parent in [('pelvis',.08,None),('chest',.60,'pelvis')]:
        z=hz+(fz-hz)*f;y=core(z,max(q[-1,1] for q in usable.values()))
        if y is None:return reject('no continuous trunk band')
        append(key,parent,[centerX,y,z])
    for k,(upper,bend,foot) in tops.items():
        base='pelvis' if k.startswith('hind') else 'chest'
        for e,p in [('Upper',upper),('Bend',bend),('Tip',foot)]:append(k+e,base,p);base=k+e
    return dict(decision='CANDIDATE',nodes=ns,worldBounds=[lo.tolist(),hi.tolist()],sectionCounts={k:len(v) for k,v in usable.items()},scope='observed four-support rest geometry; reduced 14-joint template, no learned anatomy or skin')
