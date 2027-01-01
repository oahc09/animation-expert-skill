"""Signed planar mean-value coordinates for a simple (possibly concave) authored outline."""
import math
import numpy as np
from shapely.geometry import Point,Polygon
from tools.planar_deform import points


def weights(vertices,cage):
    p=points(cage,3);x=points(vertices);poly=Polygon(p)
    if not poly.is_valid or poly.area<=0 or len(np.unique(p,axis=0))!=len(p):raise ValueError('simple nondegenerate rest outline required')
    extent=float(np.ptp(p,axis=0).max());eps=extent*1e-12;e=np.roll(p,-1,axis=0)-p
    out=np.zeros((len(x),len(p)))
    for n,v in enumerate(x):
        a=p-v;l=np.linalg.norm(a,axis=1);k=int(l.argmin())
        if l[k]<=eps:out[n,k]=1;continue
        for i,edge in enumerate(e):
            frac=np.dot(v-p[i],edge)/np.dot(edge,edge)
            if 0<=frac<=1 and np.linalg.norm(v-p[i]-frac*edge)<=eps:
                out[n,i]=1-frac;out[n,(i+1)%len(p)]=frac;break
        else:
            if not poly.contains(Point(v)):raise ValueError(f'query {n} outside simple cage')
            b=np.roll(a,-1,axis=0)
            theta=np.arctan2(a[:,0]*b[:,1]-a[:,1]*b[:,0],(a*b).sum(axis=1));half=np.tan(theta/2)
            w=(half+np.roll(half,1))/l;total=math.fsum(map(float,w))
            if not np.isfinite(w).all() or abs(total)<32*np.finfo(float).eps*sum(abs(w)):raise ValueError(f'ill-conditioned signed weights at {n}')
            out[n]=w/total
    if not np.allclose(out.sum(1),1,rtol=0,atol=1e-10) or not np.allclose(out@(p-p[0]),x-p[0],rtol=0,atol=extent*1e-9):raise ValueError('precision or partition certificate failed')
    return out


def apply(w,source,target):
    p,q=points(source,3),points(target,3);w=np.asarray(w,float)
    if p.shape!=q.shape or w.ndim!=2 or w.shape[1]!=len(p) or not np.isfinite(w).all():raise ValueError('incompatible cage binding')
    if not len(w) or not np.allclose(w.sum(1),1,rtol=0,atol=1e-10):raise ValueError('invalid partition of unity')
    a,b=Polygon(p),Polygon(q)
    if not a.is_valid or not b.is_valid or min(a.area,b.area)<=0 or a.exterior.is_ccw!=b.exterior.is_ccw:raise ValueError('crossed, collapsed or reversed target outline')
    # Even a simple target is not a no-overlap certificate for its enclosed mesh; run safeguard().
    return w@q
