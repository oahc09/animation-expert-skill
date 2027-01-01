"""Original multi-influence offline binding. Volume graph operates on occupied voxel centres, not a 2D projection."""
import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import dijkstra,connected_components
from scipy.sparse.linalg import spsolve
from scipy.optimize import minimize


def normalize(w):
    w=np.asarray(w,float)
    if w.ndim!=2 or not w.shape[0] or not w.shape[1]:raise ValueError('nonempty weight matrix required')
    sums=w.sum(1)
    if not np.isfinite(w).all() or np.min(w)<-1e-8 or np.any(sums<1e-12):raise ValueError('invalid or unsupported zero-weight row')
    w=np.maximum(w,0);return w/w.sum(1,keepdims=True)


def segment_distances(x,segments):
    x,s=np.asarray(x,float),np.asarray(segments,float)
    if x.ndim!=2 or s.ndim!=3 or s.shape[1:]!=(2,x.shape[1]) or not np.isfinite(s).all() or not np.isfinite(x).all():raise ValueError('incompatible points and segments')
    a=s[:,0];ab=s[:,1]-a;r=x[:,None,:]-a;d=(ab**2).sum(1)
    t=np.divide((r*ab).sum(2),d,out=np.zeros((len(x),len(s))),where=d>1e-24).clip(0,1)
    return np.linalg.norm(r-t[:,:,None]*ab,axis=2)


def inverse_weights(d,power=2):
    d=np.asarray(d,float)
    if np.any(np.isnan(d)) or np.any(d<0) or np.any(np.all(~np.isfinite(d),axis=1)):raise ValueError('component has no handle')
    seed=d<1e-12;w=np.where(seed.any(1,keepdims=True),seed,1/np.maximum(d,1e-12)**power)
    return normalize(w)


def voxel_graph(mask,spacing):
    mask=np.asarray(mask,bool);spacing=np.asarray(spacing,float)
    if mask.ndim!=3 or not mask.any() or spacing.shape!=(3,) or not np.all(np.isfinite(spacing)&(spacing>0)):raise ValueError('nonempty 3D mask and three positive spacings required')
    coord=np.argwhere(mask);lookup=np.full(mask.shape,-1,int);lookup[mask]=np.arange(len(coord));edges=[];weights=[]
    for ax,step in enumerate(spacing):
        t=coord.copy();t[:,ax]+=1;ok=t[:,ax]<mask.shape[ax];i=np.flatnonzero(ok);j=lookup[tuple(t[ok].T)];valid=j>=0
        edges.extend(zip(i[valid],j[valid]));weights.extend([step]*sum(valid))
    if edges:
        i,j=np.asarray(edges).T;graph=sparse.csr_matrix((np.tile(weights,2),(np.r_[i,j],np.r_[j,i])),shape=(len(coord),len(coord)))
    else:graph=sparse.csr_matrix((len(coord),len(coord)))
    return coord,graph


def validate_handles(graph,groups):
    if len(groups)<2 or any(not len(g) for g in groups):raise ValueError('every joint needs a nonempty seed')
    hs=[np.asarray(g) for g in groups]
    if any(g.ndim!=1 or not np.issubdtype(g.dtype,np.integer) or g.min()<0 or g.max()>=graph.shape[0] for g in hs):raise ValueError('bad seed indices')
    h=np.concatenate(hs)
    if len(set(h))!=len(h):raise ValueError('duplicate or conflicting seed')
    _,labels=connected_components(graph,directed=False)
    if set(labels[h])!=set(labels):raise ValueError('component has no handle')
    return hs,h


def graph_weights(graph,groups):
    hs,_=validate_handles(graph,groups)
    return inverse_weights(np.array([dijkstra(graph,directed=False,indices=g,min_only=True) for g in hs]).T)


def mesh_fields(mesh,groups,method):
    hs,h=validate_handles(mesh.graph,groups);n=len(mesh.points);m=len(hs)
    target=np.zeros((n,m))
    for j,g in enumerate(hs):target[g,j]=1
    free=np.setdiff1d(np.arange(n),h)
    if not len(free):return target
    if method=='graph':return graph_weights(mesh.graph,groups)
    if method=='heat':
        # Dirichlet seeds; nonnegative graph conductance on obtuse input, with isolated components rejected above.
        K=(mesh.D.T@sparse.diags(1/mesh.lengths)@mesh.D).tocsr()
        target[free]=spsolve(K[free,:][:,free].tocsc(),-K[free,:][:,h]@target[h])
        return normalize(target)
    if method!='bbw':raise ValueError('unknown mesh field')
    Q=(mesh.L.T@sparse.diags(1/mesh.mass)@mesh.L).tocsr()
    H=Q[free,:][:,free];b=Q[free,:][:,h]@target[h];guess=graph_weights(mesh.graph,groups)[free]
    # Actual convex constrained multi-column problem: retain shared partition unity during optimization.
    # Eliminate the last column, retaining inequality sum(first m-1)<=1 per free vertex.
    def unpack(flat):
        y=flat.reshape(len(free),m-1);return np.column_stack([y,1-y.sum(1)])
    def fn(flat):
        y=unpack(flat);hy=H@y;grad=hy+b
        return float(np.sum(y*(.5*hy+b))),(grad[:,:-1]-grad[:,[-1]]).ravel()
    jac=-np.kron(np.eye(len(free)),np.ones((1,m-1)))
    r=minimize(fn,guess[:,:-1].ravel(),jac=True,bounds=[(0,1)]*(len(free)*(m-1)),
               constraints=[{'type':'ineq','fun':lambda x:1-x.reshape(len(free),m-1).sum(1),'jac':lambda _:jac}],
               method='SLSQP',options={'ftol':1e-10,'maxiter':600})
    if not r.success:raise ValueError('BBW optimization failed: '+str(r.message))
    target[free]=unpack(r.x);return normalize(target)


def pack(weights,k):
    w=normalize(weights)
    if k not in (2,4,8):raise ValueError('only 2/4/8 influences')
    n,m=w.shape;take=min(k,m)
    ids=np.argsort(-w,axis=1,kind='stable')[:,:take];selected=np.take_along_axis(w,ids,axis=1);retained=selected.sum(1)
    exact=255*selected/retained[:,None];q=np.floor(exact).astype(int)
    order=np.argsort(-(exact-q),axis=1,kind='stable')
    for i in range(n):q[i,order[i,:255-q[i].sum()]]+=1
    full=np.zeros_like(w);np.put_along_axis(full,ids,q/255,axis=1)
    return ids,q.astype(np.uint8),full,np.maximum(0,1-retained)
