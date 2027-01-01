"""Independent 2D deformation controls, pointwise fits, plus static and swept overlap gates.
Coordinates are authored pixels; the contact tolerance is proportional to mesh extent.
The swept certificate is for straight per-vertex 2D steps, not curved trajectories or 3D contact.
"""
import numpy as np
from scipy.sparse.linalg import spsolve
from scipy.sparse.csgraph import connected_components
from tools.planar_binding import oriented
from tools.swept_faces import layer_ids,swept


def points(x,minimum=1):
    v=np.asarray(x,dtype=float)
    if v.ndim!=2 or v.shape[1]!=2 or len(v)<minimum or not np.isfinite(v).all():raise ValueError('finite 2D points required')
    return v


def mls(samples,handles,targets,mode='affine'):
    """Weighted local least squares. Similarity allows uniform scale; rigid forces unit scale."""
    v,p,q=points(samples),points(handles,2),points(targets,2)
    if p.shape!=q.shape or len(np.unique(p,axis=0))!=len(p) or mode not in ('affine','similarity','rigid'):raise ValueError('incompatible MLS handles or mode')
    if mode=='affine' and np.linalg.matrix_rank(p-p.mean(0))<2:raise ValueError('collinear affine controls')
    out=[]
    for point in v:
        r2=((p-point)**2).sum(1)
        if np.min(r2)<1e-20:out.append(q[np.argmin(r2)]);continue
        w=1/r2;w/=w.sum();pc=w@p;qc=w@q;a=p-pc;b=q-qc
        if mode=='affine':
            mat=np.linalg.solve(a.T@(w[:,None]*a),a.T@(w[:,None]*b))
        else:
            z=(w[:,None]*a*b).sum();cross=w@(a[:,0]*b[:,1]-a[:,1]*b[:,0])
            norm=np.hypot(z,cross) if mode=='rigid' else (w[:,None]*a*a).sum()
            if norm<=1e-14:raise ValueError('degenerate MLS fit')
            mat=np.array([[z,cross],[-cross,z]])/norm
        out.append((point-pc)@mat+qc)
    return np.array(out)


def cross(u,v):return u[0]*v[1]-u[1]*v[0]


def mvc(samples,cage,targets):
    """Mean-value coordinates for a simple convex, ordered cage. Vertex/edge cases are exact."""
    p,q,v=points(cage,3),points(targets,3),points(samples)
    if p.shape!=q.shape or len(np.unique(p,axis=0))!=len(p):raise ValueError('invalid cage')
    eps=1e-12*max(1,np.ptp(p,axis=0).max());edges=np.roll(p,-1,axis=0)-p
    # A simple convex polygon has all non-incident vertices on the same side of every edge;
    # local turning alone would accept a consistently turning self-crossing star.
    signs=np.array([[cross(e,x-a) for x in p] for e,a in zip(edges,p)])
    if np.min(signs)<-eps and np.max(signs)>eps or max(abs(signs.min()),abs(signs.max()))<=eps:raise ValueError('simple convex cage required')
    result=[]
    for x in v:
        a=p-x;l=np.linalg.norm(a,axis=1)
        if l.min()<=eps:result.append(q[np.argmin(l)]);continue
        signed=np.array([cross(e,x-c) for e,c in zip(edges,p)])
        if np.min(signed)<-eps and np.max(signed)>eps:raise ValueError('outside supported cage')
        t=None
        for i,(c,e,s) in enumerate(zip(p,edges,signed)):
            if abs(s)<=eps:
                frac=(x-c)@e/(e@e)
                if 0<=frac<=1:t=(1-frac)*q[i]+frac*q[(i+1)%len(q)];break
        if t is not None:result.append(t);continue
        b=np.roll(a,-1,axis=0)
        half=np.array([cross(e,f) for e,f in zip(a,b)])/(l*np.roll(l,-1)+(a*b).sum(1))
        w=(np.roll(half,1)+half)/l;result.append((w/w.sum())@q)
    return np.array(result)


def laplacian_edit(mesh,handles,targets):
    """Preserve rest differential coordinates using mass-weighted least squares and exact anchors."""
    h=np.asarray(handles);q=points(targets)
    if h.ndim!=1 or not np.issubdtype(h.dtype,np.integer) or len(q)!=len(h) or len(np.unique(h))!=len(h) or not np.all((h>=0)&(h<len(mesh.points))):raise ValueError('invalid anchor indices')
    _,labels=connected_components(mesh.graph,directed=False)
    if set(labels)!=set(labels[h]):raise ValueError('unanchored component')
    free=np.setdiff1d(np.arange(len(mesh.points)),h);v=mesh.points.copy();v[h]=q
    if len(free):
        from scipy.sparse import diags
        Q=(mesh.L.T@diags(1/mesh.mass)@mesh.L).tocsr()
        rhs=-Q[free,:][:,h]@(q-mesh.points[h])
        v[free]+=spsolve(Q[free,:][:,free].tocsc(),rhs).reshape(-1,2)
    return v


def overlap_polygon(a,b):
    """Clip triangle a against the halfplanes of the CCW triangle b."""
    poly=list(a)
    for left,right in zip(b,np.roll(b,-1,axis=0)):
        if not poly:return 0.
        clipped=[];prev=poly[-1];d0=cross(right-left,prev-left)
        for x in poly:
            d1=cross(right-left,x-left)
            if (d0>=0)!=(d1>=0):clipped.append(prev+(x-prev)*(d0/(d0-d1)))
            if d1>=0:clipped.append(x)
            prev,d0=x,d1
        poly=clipped
    return abs(sum(cross(a,b) for a,b in zip(poly,poly[1:]+poly[:1])))/2 if len(poly)>=3 else 0.


def surface(mesh,candidate,*,face_layers=None):
    v=points(candidate)
    if v.shape!=mesh.points.shape:raise ValueError('incorrect vertex count')
    f=mesh.faces;a=oriented(v,f);ref=oriented(mesh.points,f);tri=v[f].copy();neg=a<0;tri[neg]=tri[neg][:,[0,2,1]]
    low,high=tri.min(1),tri.max(1)
    extent=float(np.ptp(v,axis=0).max());eps=max(1.,extent**2)*1e-12
    layers=layer_ids(len(f),face_layers);hits=[];max_area=0.
    for i in range(len(f)):
        other=np.flatnonzero(np.all(np.minimum(high[i],high[i+1:])-np.maximum(low[i],low[i+1:])>0,axis=1))+i+1
        for j in other:
            if layers[i]!=layers[j]:continue
            area=overlap_polygon(tri[i],tri[j])
            if area>eps:hits.append([i,int(j)]);max_area=max(max_area,area)
    return {'nonpositiveFaces':int((a/ref<=1e-10).sum()),'overlapPairs':hits,'maxOverlapAreaPx2':float(max_area),'minAreaRatio':float(min(a/ref))}


def path_min_area_ratio(mesh,candidate):
    """Exact minimum signed area along a straight vertex step; per face it is a quadratic."""
    p=mesh.points;faces=mesh.faces;rest=oriented(p,faces)
    end=oriented(candidate,faces)/rest;half=oriented((p+candidate)/2,faces)/rest
    # f(t)=1 + b*t + a*t*t.
    a=2*(end+1-2*half);b=end-1-a
    at=np.divide(-b,2*a,out=np.zeros_like(a),where=a>1e-15)
    good=(a>1e-15)&(at>0)&(at<1)
    mins=np.minimum(1,end);mins[good]=np.minimum(mins[good],1+b[good]*at[good]+a[good]*at[good]**2)
    return float(min(mins))


def safeguard(mesh,proposal,anchors,*,max_halvings=16,face_layers=None):
    proposal=points(proposal);idx=np.asarray(anchors)
    if (proposal.shape!=mesh.points.shape or idx.ndim!=1 or not len(idx) or not np.issubdtype(idx.dtype,np.integer) or idx.min()<0 or idx.max()>=len(proposal)
            or type(max_halvings)!=int or not 0<=max_halvings<=32):raise ValueError('invalid step request')
    def valid(s):return not s['nonpositiveFaces'] and not s['overlapPairs']
    if not valid(surface(mesh,mesh.points,face_layers=face_layers)):raise ValueError('rest layout is already invalid')
    wanted=surface(mesh,proposal,face_layers=face_layers);first=None
    for i in range(max_halvings+1):
        scale=2.**(-i);candidate=mesh.points+(proposal-mesh.points)*scale;st=wanted if i==0 else surface(mesh,candidate,face_layers=face_layers)
        path_min=path_min_area_ratio(mesh,candidate)
        if valid(st) and path_min>1e-10:
            crossing=swept(mesh,candidate,face_layers)['firstPositiveInterval']
            if crossing is not None:
                if first is None:first=dict(**crossing,stepTested=scale)
                continue
            residual=float(np.linalg.norm(candidate[idx]-proposal[idx],axis=1).max())
            return candidate,{'status':'EXACT' if i==0 else 'PARTIAL_STEP_NOT_EXACT','step':scale,
                'pathMinAreaRatio':path_min,'anchorResidualPx':residual,'rejectedPath':first,'proposal':wanted,'accepted':st}
    return mesh.points.copy(),{'status':'NO_VALID_TESTED_STEP','step':0.,'anchorResidualPx':float(np.linalg.norm(proposal[idx]-mesh.points[idx],axis=1).max()),
                               'rejectedPath':first,'proposal':wanted,'accepted':surface(mesh,mesh.points,face_layers=face_layers)}
