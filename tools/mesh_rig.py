"""Nonlearned 3-D template embedding. The solver sees only an unlabeled triangle soup and a named prior."""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

def occupancy(tri,res):
    tri=np.asarray(tri,float)
    if tri.ndim!=3 or tri.shape[1:]!=(3,3) or not len(tri) or len(tri)>100000 or not np.isfinite(tri).all():raise ValueError('finite triangle soup required')
    if type(res)!=int or not 12<=res<=96:raise ValueError('resolution must be 12..96')
    lo=tri.min((0,1));hi=tri.max((0,1));ext=hi-lo
    if ext.min()<1e-8:raise ValueError('mesh must have 3-D extent')
    h=ext.max()/res;orig=lo-2*h;shape=(np.ceil(ext/h)+5).astype(int);shell=np.zeros(shape,bool)
    for v in tri:
        n=max(1,int(np.ceil(max(np.linalg.norm(v[(i+1)%3]-v[i]) for i in range(3))/(h*.45))))
        a,b=np.triu_indices(n+1);u=a/n;w=(b-a)/n
        points=v[0]+u[:,None]*(v[1]-v[0])+w[:,None]*(v[2]-v[0]);nodes=np.rint((points-orig)/h).astype(int);shell[tuple(nodes.T)]=1
    inside=ndimage.binary_fill_holes(shell)
    return lo,hi,orig,h,shell,inside

def fit(tri,template,res=48,pins=None,align_trunk=False):
    pins={} if pins is None else pins
    if not isinstance(template,list) or any(not isinstance(v,dict) or not isinstance(v.get('id'),str) or 'parent' not in v or not isinstance(v['parent'],(str,type(None))) or 'normalized' not in v for v in template):raise ValueError('expected named joint records with parent and normalized XYZ')
    if not isinstance(pins,dict):raise ValueError('pins must be a joint-to-position map')
    ids=[v['id'] for v in template];im={x:i for i,x in enumerate(ids)}
    if len(ids)!=len(im) or not ids or len(ids)>256 or sum(t['parent'] is None for t in template)!=1:raise ValueError('one rooted, uniquely named tree required')
    if any(k not in im for k in pins):raise ValueError('unknown locked joint')
    if any(not isinstance(k,str) or not k for k in ids):raise ValueError('invalid stable joint name')
    parents=[];order=[];children=[[] for _ in ids]
    for i,t in enumerate(template):
        seen={ids[i]};p=t['parent']
        while p is not None:
            if p not in im or p in seen:raise ValueError('unknown or cyclic parent')
            seen.add(p);p=template[im[p]]['parent']
        if t['parent'] is None:root=i;parents.append(None)
        else:j=im[t['parent']];parents.append(j);children[j].append(i)
        order.append((len(seen),i))
    order.sort()
    lo,hi,orig,h,shell,inside=occupancy(tri,res);D=float(np.linalg.norm(hi-lo));dt=ndimage.distance_transform_edt(inside)*h
    grid=np.argwhere(inside);xyz=orig+h*grid;tree=cKDTree(xyz);dist=dt[tuple(grid.T)]
    prior=np.asarray([t['normalized'] for t in template],float)
    if prior.shape!=(len(ids),3) or not np.isfinite(prior).all():raise ValueError('finite normalized XYZ prior required')
    prior=lo+prior*(hi-lo);raw_prior=prior.copy();delta_axis=np.zeros(3)
    if align_trunk:
        # User explicitly declares an upright biped. Median central torso cross-sections resist asymmetric extended hands.
        normalized=(xyz-lo)/(hi-lo);band=(normalized[:,1]>.37)&(normalized[:,1]<.61)&(abs(normalized[:,0]-.5)<.18)
        slices=[np.median(xyz[(grid[:,1]==y)&band],axis=0) for y in np.unique(grid[band,1]) if np.count_nonzero((grid[:,1]==y)&band)>=5]
        if len(slices)<3:raise ValueError('upright centreline unsupported at this resolution')
        center=np.median(slices,axis=0);delta_axis[[0,2]]=center[[0,2]]-((lo+hi)*.5)[[0,2]];prior+=delta_axis

    pairs=[];local=[]
    for i,p in enumerate(prior):
        if ids[i] in pins:
            pin=np.asarray(pins[ids[i]],float)
            if pin.shape!=(3,) or not np.isfinite(pin).all():raise ValueError('finite locked point required')
            candidates=pin[None];loss=np.array([0.])
        else:
            ix=tree.query_ball_point(p,.13*D)
            if not ix:ix=[int(tree.query(p)[1])]
            ix=np.array(ix);delta=(xyz[ix]-p)/D
            # Candidate unary costs favor a medial location *as well as* prior proportions.
            # Sample spatially distinct centres, not 12 copies of one local optimum.
            costs=(delta**2).sum(1)*5-.28*np.minimum(dist[ix]/D,.08);rank=np.argsort(costs,kind='stable');chosen=[]
            for k in rank:
                if all(np.linalg.norm(xyz[ix[k]]-xyz[ix[v]])>1.45*h for v in chosen):
                    chosen.append(k)
                    if len(chosen)==10:break
            candidates=xyz[ix[chosen]];loss=costs[chosen]
        pairs.append(candidates);local.append(loss.copy())
    options={};ts=np.linspace(0,1,19)
    def choices(a,b,ideal):
        u=pairs[a][:,None,:];v=pairs[b][None,:,:];dv=v-u;length=np.linalg.norm(dv,axis=-1)
        if np.linalg.norm(ideal)<1e-9:raise ValueError('unexplained zero-length prior bone')
        samples=u[:,:,None,:]+dv[:,:,None,:]*ts[None,None,:,None];ijk=np.rint((samples-orig)/h).astype(int);sh=np.array(inside.shape)
        legal=((ijk>=0)&(ijk<sh)).all(-1);k=ijk.clip(0,sh-1);supported=legal&inside[k[...,0],k[...,1],k[...,2]]
        out=1-supported.mean(2)
        return (2.5*((length-np.linalg.norm(ideal))/D)**2+.015*(1-(dv@ideal)/(np.maximum(length,1e-12)*np.linalg.norm(ideal)))+
                .042*out**2+np.where(length<.18*np.linalg.norm(ideal),2.,0.)),out
    outcost={}
    for _,b in reversed(order):
        a=parents[b]
        if a is None:continue
        cost,out=choices(a,b,prior[b]-prior[a]);cost+=local[b][None,:];sel=cost.argmin(1);local[a]+=cost[np.arange(len(sel)),sel];options[b]=sel;outcost[b]=out
    selected={root:int(local[root].argmin())};nodes=[]
    for _,i in order:
        parent=parents[i]
        if parent is not None:selected[i]=int(options[i][selected[parent]])
        idx=selected[i];point=pairs[i][idx];k=np.rint((point-orig)/h).astype(int);in_cell=bool(np.all(k>=0)&np.all(k<inside.shape)) and inside[tuple(k)]
        outside=0. if parent is None else float(outcost[i][selected[parent],idx])
        delta=point-(pairs[parent][selected[parent]] if parent is not None else np.zeros(3));zero=parent is not None and np.linalg.norm(delta)<1e-8
        if zero:raise ValueError('zero-length resulting joint; review conflicting locks')
        warn=[]
        if not in_cell:warn.append('LOCK_OUTSIDE_OCCUPANCY')
        if outside>.40:warn.append('SEGMENT_OUTSIDE_OR_DISCONNECTED')
        if np.linalg.norm(point-prior[i])>.12*D:warn.append('PRIOR_TOO_FAR')
        nodes.append(dict(id=ids[i],parent=ids[parent] if parent is not None else None,world=point.tolist(),localRestTranslation=delta.tolist(),locked=ids[i] in pins,
                          prior=raw_prior[i].tolist(),alignedPrior=prior[i].tolist(),candidateCount=len(pairs[i]),boneOutsideFraction=outside,warnings=warn))
    sealed=int(np.count_nonzero(inside&~shell));globalwarn=[] if sealed>=10 else ['NO_SEALED_INTERIOR']
    return dict(method='template-tree dynamic programming; nonlearned; explicit Y-up, canonical X symmetry orientation (does not mirror geometry)',resolution=res,trunkAlignment=delta_axis.tolist(),units='input scene units',worldBounds=[lo.tolist(),hi.tolist()],
                surfaceVoxels=int(shell.sum()),sealedInteriorVoxels=sealed,components=int(ndimage.label(inside)[1]),voxelStep=h,nodes=nodes,problem=globalwarn,
                decision='REVIEW' if globalwarn or any(n['warnings'] for n in nodes) else 'CANDIDATE')
