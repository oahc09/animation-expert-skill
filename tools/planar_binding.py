"""Clean-room 2-D offline binding: graph distance, heat diffusion, bounded biharmonic, ARAP.
Only two handle groups (moving/fixed); coordinates are authored pixels, positive y down.
"""
from collections import defaultdict
from dataclasses import dataclass
from math import cos, radians, sin
import numpy as np
from scipy import sparse
from scipy.optimize import minimize
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import factorized, spsolve

def oriented(v, f):
    a, b, c = v[f].transpose(1, 0, 2)
    ab, ac = b-a, c-a
    return ab[:, 0]*ac[:, 1]-ab[:, 1]*ac[:, 0]

@dataclass
class Mesh:
    points: np.ndarray
    faces: np.ndarray
    def __post_init__(self):
        v, f = np.asarray(self.points, dtype=float), np.asarray(self.faces)
        if (v.ndim != 2 or v.shape[1] != 2 or not np.isfinite(v).all() or
            f.ndim != 2 or f.shape[1] != 3 or not len(f) or
            not np.issubdtype(f.dtype, np.integer) or f.min()<0 or f.max()>=len(v)):
            raise ValueError("invalid indexed planar triangles")
        areas = oriented(v,f)
        if np.any(areas<=1e-12): raise ValueError("degenerate or reversed rest triangle")
        if len(np.unique(np.sort(f,axis=1),axis=0))!=len(f): raise ValueError("duplicate face")
        self.points, self.faces = v, f
        accum, count = defaultdict(float), defaultdict(int)
        mass = np.zeros(len(v))
        for (a,b,c),double_area in zip(f,areas):
            for i,j,k in ((a,b,c),(b,c,a),(c,a,b)):
                key = tuple(sorted((i,j)))
                count[key]+=1
                accum[key]+=float((v[i]-v[k])@(v[j]-v[k]))/(2*double_area)
                mass[k]+=double_area/6
        if np.any(mass<=0) or max(count.values())>2: raise ValueError("unreferenced vertex or nonmanifold edge")
        edges = self.edges = np.array(sorted(accum))
        self.mass = mass
        rows=np.arange(len(edges)); i,j=edges.T
        D = self.D = sparse.csr_matrix((np.r_[np.ones(len(i)),-np.ones(len(j))],(np.r_[rows,rows],np.r_[i,j])),shape=(len(edges),len(v)))
        self.L=D.T @ sparse.diags([accum[tuple(e)] for e in edges]) @ D
        self.lengths=np.linalg.norm(v[i]-v[j],axis=1)
        self.graph=sparse.csr_matrix((np.tile(self.lengths,2),(np.r_[i,j],np.r_[j,i])),shape=(len(v),len(v)))

    def controls(self,moving,fixed):
        a,b=np.asarray(moving), np.asarray(fixed)
        for g in (a,b):
            if (g.ndim!=1 or not len(g) or not np.issubdtype(g.dtype,np.integer)
                or g.min()<0 or g.max()>=len(self.points)): raise ValueError("invalid handle indices")
        a,b=np.unique(a),np.unique(b)
        if len(np.intersect1d(a,b)): raise ValueError("conflicting handles")
        _,labels=connected_components(self.graph,directed=False)
        if set(labels)!=set(labels[np.r_[a,b]]): raise ValueError("component without a handle")
        return a,b

    def weights(self,moving,fixed,method):
        a,b=self.controls(moving,fixed)
        n=len(self.points)
        w=np.zeros(n);w[a]=1.
        fixed_ids=np.r_[a,b]; free=np.setdiff1d(np.arange(n),fixed_ids)
        if method not in ('euclidean','graph','heat','bbw'): raise ValueError("unknown binding method")
        if not len(free):return w
        if method in ('euclidean','graph'):
            def distance(anchors):
                if method=='euclidean':
                    return np.min([np.linalg.norm(self.points-self.points[i],axis=1) for i in anchors],axis=0)
                return dijkstra(self.graph,directed=False,indices=anchors,min_only=True)
            da,db=distance(a),distance(b)
            overlap=np.isfinite(da)&np.isfinite(db)
            # Components with only fixed/moving handles stay rigidly fixed/moving.
            w[np.isfinite(da)&~np.isfinite(db)]=1.
            denom=da[overlap]**2+db[overlap]**2
            if np.any(denom==0): raise ValueError("coincident opposing Euclidean handles")
            w[overlap]=db[overlap]**2/denom
        elif method=='heat':
            # Separate positive impulse densities at the two sets, a single implicit heat step.
            # Use a positive edge conductance on obtuse meshes for this diffusion method.
            D=self.D
            posL=D.T @ sparse.diags(1/self.lengths) @ D
            t=np.median(self.lengths)**3*4
            A=sparse.diags(self.mass)+t*posL
            density=np.zeros((n,2));density[a,0]=self.mass[a];density[b,1]=self.mass[b]
            field=spsolve(A.tocsc(),density)
            total=field.sum(axis=1)
            if not np.isfinite(field).all() or np.any(total<=0):raise ValueError("unresolved heat influence")
            w=np.clip(field[:,0]/total,0,1)
        else:
            # Minimize w' L' M^-1 L w, boxed to [0,1]; complement 1-w is the other group.
            Q=(self.L.T @ sparse.diags(1/self.mass) @ self.L).tocsr()
            H=Q[free,:][:,free]; b0=Q[free,:]@w
            def fun(x):
                hx=H@x
                return float(x@(0.5*hx+b0)), hx+b0
            fit=minimize(fun,self.weights(a,b,'graph')[free],jac=True,
                         bounds=[(0.,1.)]*len(free),method='L-BFGS-B',
                         options={'ftol':1e-14,'gtol':1e-8,'maxiter':4000,'maxls':45})
            if not fit.success:raise ValueError("BBW did not converge: "+fit.message)
            w[free]=fit.x
        w[a]=1.;w[b]=0.
        return w

    def pose(self,weights,pivot,deg):
        phi=radians(deg); R=np.array([[cos(phi),-sin(phi)],[sin(phi),cos(phi)]])
        p=self.points;w=np.asarray(weights)
        if w.shape!=(len(p),) or not np.isfinite(w).all() or np.any((w<0)|(w>1)):raise ValueError("invalid weights")
        return p+w[:,None]*((p-pivot)@R.T+pivot-p)

    def arap(self,initial,handles,iterations=60):
        v=self.points; v1=np.asarray(initial,dtype=float).copy()
        fixed=np.unique(handles);free=np.setdiff1d(np.arange(len(v)),fixed)
        if not len(fixed) or not len(free):raise ValueError("ARAP needs anchors and free vertices")
        _,labels=connected_components(self.graph,directed=False)
        if set(labels)!=set(labels[fixed]): raise ValueError("ARAP component without anchor")
        i,j=self.edges.T; p=v[i]-v[j]; L=(self.D.T@self.D).tocsr()
        solve=factorized(L[free,:][:,free].tocsc()); known=L[free,:][:,fixed]@v1[fixed]
        for _ in range(iterations):
            q=v1[i]-v1[j]
            C=np.zeros((len(v),2,2))
            cov=q[:,:,None]*p[:,None,:]
            np.add.at(C,i,cov);np.add.at(C,j,cov)
            u,_,vt=np.linalg.svd(C)
            u[:,:,-1]*=np.where(np.linalg.det(u@vt)<0,-1.,1.)[:,None]
            R=u@vt; qp=np.einsum('nij,nj->ni',(R[i]+R[j])/2,p)
            rhs=(self.D.T@qp)[free]-known
            v1[free]=np.column_stack([solve(rhs[:,k]) for k in (0,1)])
        return v1

    def metrics(self,candidate,holdout):
        v=np.asarray(candidate);i,j=self.edges.T
        if v.shape!=self.points.shape or not np.isfinite(v).all():raise ValueError('invalid posed mesh')
        area=oriented(v,self.faces)/oriented(self.points,self.faces)
        strain=abs(np.linalg.norm(v[i]-v[j],axis=1)/self.lengths-1)
        return dict(fixedRegionMeanPx=float(np.linalg.norm((v-self.points)[holdout],axis=1).mean()),
                    edgeStrainP95=float(np.percentile(strain,95)),nonpositiveFaces=int(np.count_nonzero(area<=0)),
                    minAreaRatio=float(area.min()))


def raster_mesh(mask):
    """One square per foreground pixel. Coordinates are integer cell corners."""
    mask=np.asarray(mask,dtype=bool)
    if mask.ndim!=2 or not np.any(mask): raise ValueError("empty or invalid mask")
    ids={};faces=[]
    for y,x in np.argwhere(mask):
        corners=((x,y),(x+1,y),(x+1,y+1),(x,y+1))
        q=[ids.setdefault(k,len(ids)) for k in corners]
        faces.extend(((q[0],q[1],q[2]),(q[0],q[2],q[3])))
    return Mesh(np.array(list(ids)),np.array(faces))
