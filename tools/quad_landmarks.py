"""Geometry-only quadruped foot landmarks. Y is up; +Z forward and X side are declared.
A low cross-section must form four persistent, separate closed components. No labels, skin or source joints.
"""
from collections import defaultdict
import numpy as np

def slices(tri,y):
    tri=np.asarray(tri,float);diam=np.linalg.norm(np.ptp(tri,axis=(0,1)));eps=diam*1e-6
    if not np.isfinite(tri).all() or diam<=0:raise ValueError('finite nonzero mesh required')
    edges=set();coords={}
    for face in tri:
        hits=[]
        for a,b in zip(face,np.roll(face,-1,axis=0)):
            if (a[1]<y<=b[1]) or (b[1]<y<=a[1]):
                v=a+(b-a)*((y-a[1])/(b[1]-a[1]));k=tuple(np.rint(v[[0,2]]/eps).astype(int));coords[k]=v[[0,2]];hits.append(k)
        if len(hits)==2 and hits[0]!=hits[1]:edges.add(tuple(sorted(hits)))
    neighbors=defaultdict(set)
    for a,b in edges:neighbors[a].add(b);neighbors[b].add(a)
    loops=[];todo=set(neighbors)
    while todo:
        seed=min(todo);q=[seed];group=set(q)
        for a in q:
            for b in neighbors[a]-group:group.add(b);q.append(b)
        todo-=group
        if len(group)<3 or any(len(neighbors[a])!=2 for a in group):continue
        ids=[seed];prev=None;k=seed
        for _ in range(len(group)):
            v=min(neighbors[k]-{prev});prev,k=k,v
            if k==seed:break
            ids.append(k)
        if len(ids)!=len(group) or k!=seed:continue
        p=np.array([coords[j] for j in ids]);after=np.roll(p,-1,axis=0);cross=p[:,0]*after[:,1]-after[:,0]*p[:,1];a=cross.sum()
        if abs(a)<eps**2:continue
        loops.append(((cross[:,None]*(p+after)).sum(0)/(3*a),abs(a)*.5))
    return sorted(loops,key=lambda v:tuple(v[0]))

def infer(tri,*,forward=1):
    if forward not in (-1,1):raise ValueError('declare canonical forward Z sign')
    tri=np.asarray(tri,float)
    if tri.ndim!=3 or tri.shape[1:]!=(3,3) or not len(tri) or len(tri)>100000 or not np.isfinite(tri).all():raise ValueError('expected finite triangle soup')
    lo,hi=tri.min((0,1)),tri.max((0,1));span=hi-lo
    if np.min(span)<=0:raise ValueError('degenerate mesh')
    height=span[1];bands=(.025,.048,.072,.095);groups=[]
    def abstain(why):return {'decision':'REVIEW','reason':why,'landmarks':{},'bands':list(bands)}
    for t in bands:
        loops=slices(tri,lo[1]+height*t)
        if len(loops)!=4:return abstain('four closed contours absent at a low slice')
        centers=np.array([c for c,a in loops]);areas=np.array([a for c,a in loops])
        if areas.min()<.08*areas.max():return abstain('strongly asymmetric contour areas')
        z=np.argsort(forward*centers[:,1]);hind,fore=centers[z[:2]],centers[z[2:]];hind=hind[np.argsort(hind[:,0])];fore=fore[np.argsort(fore[:,0])]
        if np.min(fore[:,1]*forward)-np.max(hind[:,1]*forward)<.18*height:return abstain('fore/hind not separated')
        if min(hind[1,0]-hind[0,0],fore[1,0]-fore[0,0])<.06*height:return abstain('feet not laterally separated')
        groups.append([*hind,*fore])
    groups=np.array(groups);center=np.median(groups,axis=0)
    if np.max(np.linalg.norm(groups-center[None,:],axis=-1))>.09*height:return abstain('low contours are not persistent')
    landmarks={}
    for key,point in zip(('hindMinus','hindPlus','foreMinus','forePlus'),center):
        landmarks[key]=[float(point[0]),float(lo[1]+.055*height),float(point[1])]
    return {'decision':'CANDIDATE','landmarks':landmarks,'bands':list(bands),'reason':'four persistent geometric supports, anatomical ankle height not inferred'}
