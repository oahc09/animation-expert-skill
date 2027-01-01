"""Continuous positive-area overlap of linearly moving, positively oriented triangles in the plane.
For each candidate pair, all 18 edge/vertex orientations are quadratic in t. Their signs are
constant between consecutive roots: strict half-plane separation is tested in each open cell.
Tangencies with zero area do not count. This is float64 at published tolerances, not exact predicates.
"""
import math
import numpy as np


def det(a,b):return a[...,0]*b[...,1]-a[...,1]*b[...,0]


def layer_ids(n,layers):
    if layers is None:return np.zeros(n,dtype=int)
    a=np.asarray(layers)
    if a.shape!=(n,) or not np.issubdtype(a.dtype,np.integer):raise ValueError('one integer authored semantic layer per face required')
    return a


def coefficients(a,da,b,db):
    # Rows correspond to each edge of A; columns to each vertex of B.
    e=np.roll(a,-1,axis=0)-a;de=np.roll(da,-1,axis=0)-da
    v=b[None,:,:]-a[:,None,:];dv=db[None,:,:]-da[:,None,:]
    return np.stack((det(de[:,None,:],dv),det(de[:,None,:],v)+det(e[:,None,:],dv),det(e[:,None,:],v)),axis=-1)


def roots(coeff):
    times=[0.,1.];eps=32*np.finfo(float).eps
    for a,b,c in coeff.reshape(-1,3):
        scale=max(abs(a),abs(b),abs(c))
        if not scale:continue
        a,b,c=a/scale,b/scale,c/scale
        if abs(a)<=eps:
            if abs(b)>eps:times.append(-c/b)
            continue
        dis=b*b-4*a*c
        if dis<0:continue
        q=-.5*(b+math.copysign(math.sqrt(dis),b))
        if q:times.extend([q/a,c/q])
        else:times.append(-b/(2*a))
    return np.unique([x for x in times if 0<=x<=1])


def swept(mesh,end,layers=None):
    """Earliest positive-area overlap cell; a shared edge cannot cross while both faces stay positive."""
    start=np.asarray(mesh.points,float);end=np.asarray(end,float);f=np.asarray(mesh.faces)
    if start.shape!=end.shape or not np.isfinite(end).all():raise ValueError('invalid linear end pose')
    layer=layer_ids(len(f),layers);q0=start[f];q1=end[f];low=np.minimum(q0.min(1),q1.min(1));high=np.maximum(q0.max(1),q1.max(1))
    best=None;tested=0
    for i in range(len(f)):
        cand=np.flatnonzero((layer[i+1:]==layer[i])&np.all(np.minimum(high[i],high[i+1:])>np.maximum(low[i],low[i+1:]),axis=1))+i+1
        for j in cand:
            # Neighboring consistently oriented faces stay on opposite sides of this shared edge.
            if np.count_nonzero(f[i][:,None]==f[j][None,:])>=2:continue
            a,b=q0[i],q0[j];da=q1[i]-a;db=q1[j]-b
            # Remove common origin & uniform pair scale; relative motion cancels common translation.
            scale=float(max(np.max(np.abs(a-a[0])),np.max(np.abs(b-a[0])),np.max(np.abs(da-da[0])),np.max(np.abs(db-da[0]))))
            if scale==0:continue
            b=(b-a[0])/scale;a=(a-a[0])/scale;db=(db-da[0])/scale;da=(da-da[0])/scale
            c=np.concatenate([coefficients(a,da,b,db),coefficients(b,db,a,da)],axis=0)
            tested+=1;edges=roots(c);x=(edges[:-1]+edges[1:])*.5
            # Each directed CCW edge must have some point of the other triangle strictly inside.
            val=(c[:,:,0,None]*x+c[:,:,1,None])*x+c[:,:,2,None]
            inside=(val.max(axis=1)>64*np.finfo(float).eps).all(axis=0)
            hits=np.flatnonzero(inside)
            if len(hits):
                k=hits[0];t=float(edges[k])
                if best is None or t<best['from']:
                    best={'pair':[int(i),int(j)],'layer':int(layer[i]),'from':t,'to':float(edges[k+1]),'witness':float(x[k])}
    return dict(firstPositiveInterval=best,pairsTested=tested)
