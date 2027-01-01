"""Offline editable vector boolean/morph/repeater compiler (rings, not bitmap masks). Coordinates: document units."""
import math
import numpy as np
from scipy.optimize import linear_sum_assignment
from shapely.geometry import Polygon,MultiPolygon,GeometryCollection,LinearRing
from shapely.geometry.polygon import orient
from shapely import affinity

def rings_of(poly):
    if poly.is_empty:return []
    if isinstance(poly,(GeometryCollection,MultiPolygon)):
        return [r for g in poly.geoms if isinstance(g,(Polygon,MultiPolygon,GeometryCollection)) for r in rings_of(g)]
    if not isinstance(poly,Polygon):return [] # touching-only intersection has no filled area
    poly=orient(poly,sign=1.);return [list(map(list,poly.exterior.coords[:-1])),*[list(map(list,h.coords[:-1])) for h in poly.interiors]]
def hierarchy(rings,allow_disjoint_point_contacts=False):
    if not isinstance(rings,list) or not 0<len(rings)<=128:raise ValueError('expected 1..128 contours')
    polys=[]
    for r in rings:
        v=np.asarray(r,float)
        if v.ndim!=2 or v.shape[1]!=2 or not 3<=len(v)<=8192 or not np.isfinite(v).all() or abs(v).max()>1e5:raise ValueError('bad closed contour')
        p=Polygon(v)
        if not p.is_valid or not p.area:raise ValueError('singular or crossed contour')
        polys.append(p)
    parents=[]
    for i,p in enumerate(polys):
        for j,q in enumerate(polys[:i]):
            shared=p.boundary.intersection(q.boundary)
            if not shared.is_empty and not (allow_disjoint_point_contacts and p.touches(q) and shared.geom_type in ('Point','MultiPoint')):raise ValueError('contours intersect or touch; resolve explicitly')
        contains=[(q.area,j) for j,q in enumerate(polys) if i!=j and q.contains(p)]
        parents.append(min(contains)[1] if contains else None)
    return polys,parents
def filled(rings):
    ps,parents=hierarchy(rings,allow_disjoint_point_contacts=True);s=GeometryCollection()
    for p in ps:s=s.symmetric_difference(p)
    return s
def boolean(a,b,op):
    methods={'union':'union','intersection':'intersection','difference':'difference','xor':'symmetric_difference'}
    if op not in methods:raise ValueError('unsupported boolean')
    return rings_of(getattr(filled(a),methods[op])(filled(b)))
def sample_ring(poly,n,positive):
    c=orient(poly,sign=1. if positive else -1.).exterior
    return np.array([c.interpolate(i/n,normalized=True).coords[0] for i in range(n)])
def match(left,right,n=48,mapping=None,margin=1e-7):
    if type(n)!=int or not 4<=n<=256:raise ValueError('sample count must be 4..256')
    ps,P=hierarchy(left);qs,Q=hierarchy(right)
    if len(ps)!=len(qs):raise ValueError('topology mismatch: explicit fallback required')
    manual=mapping is not None
    if manual:
        if len(mapping)!=len(ps) or set(mapping)!=set(range(len(qs))):raise ValueError('invalid explicit map')
        for i,j in enumerate(mapping):
            if (mapping[P[i]] if P[i] is not None else None)!=Q[j]:raise ValueError('mapping exchanges outer ring and hole or parents')
    paired={}
    def children(a,b,depth):
        U=[i for i,p in enumerate(P) if p==a];V=[i for i,p in enumerate(Q) if p==b]
        if len(U)!=len(V):raise ValueError('hierarchy mismatch: explicit fallback required')
        if not U:return
        if manual:orders=[V.index(mapping[i]) for i in U]
        else:
            def desc(p,allp,parent):
                base=allp[parent] if parent is not None else filled_aggregate(allp)
                x0,y0,x1,y1=base.bounds;c=np.array(p.centroid.coords[0]);return np.r_[(c-[x0,y0])/np.maximum([x1-x0,y1-y0],1e-9),math.log(p.area/base.area)*.25]
            A=np.array([desc(ps[i],ps,a) for i in U]);B=np.array([desc(qs[i],qs,b) for i in V]);cost=np.linalg.norm(A[:,None]-B,axis=2)
            ii,jj=linear_sum_assignment(cost);orders=jj.tolist();best=cost[ii,jj].sum()
            if len(U)>1:
                for i,j in zip(ii,jj):
                    c=cost.copy();c[i,j]=1e18;y,z=linear_sum_assignment(c)
                    if c[y,z].sum()-best<=margin:raise ValueError('ambiguous pairing: provide explicit contour map')
        for i,k in zip(U,orders):
            j=V[k];u=sample_ring(ps[i],n,depth%2==0);v=sample_ring(qs[j],n,depth%2==0)
            # Cyclic start correspondence is computed in translation-/scale-neutral space.
            def centered(x):
                x=x-x.mean(0);return x/max(1e-12,np.linalg.norm(x))
            c,d=centered(u),centered(v);shift=min(range(n),key=lambda t:np.sum((c-np.roll(d,t,axis=0))**2))
            paired[i]=dict(to=j,hole=bool(depth%2),a=u.tolist(),b=np.roll(v,shift,axis=0).tolist());children(i,j,depth+1)
    def filled_aggregate(ls):
        # Bounds, area scale only. Rings need not be merged into one polygon.
        from shapely.ops import unary_union
        return unary_union(ls)
    children(None,None,0);return [paired[i] for i in range(len(ps))]
def repeat(poly,copies,offset,step,angle,start_alpha,end_alpha,anchor=(0,0)):
    if not np.isfinite([copies,offset,*step,angle,start_alpha,end_alpha,*anchor]).all() or not 0<=copies<=64 or not 0<=start_alpha<=1 or not 0<=end_alpha<=1:raise ValueError('bad repeater')
    output=[]
    for i in reversed(range(int(copies))):
        k=i+offset;q=affinity.rotate(poly,angle*k,origin=anchor);q=affinity.translate(q,step[0]*k,step[1]*k)
        output.append(dict(index=i,alpha=start_alpha+(end_alpha-start_alpha)*i/copies,rings=rings_of(q)))
    return output
