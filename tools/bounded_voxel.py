"""Bounded biharmonic coordinates on a uniform 3-D occupied-cell grid.
Minimize .5||L W||², with hard Dirichlet rows and a simplex in EVERY free voxel.
This graph discretization is not a tetrahedral finite-element implementation.
"""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from tools.volumetric_binding import validate_handles

def simplex(x):
    """Euclidean row projection, not clipping or normalize-after-the-fact."""
    x=np.asarray(x,float);sort=np.sort(x,axis=1)[:,::-1]
    quot=(np.cumsum(sort,axis=1)-1)/np.arange(1,x.shape[1]+1)
    rho=np.maximum(np.sum(sort>quot,axis=1)-1,0)
    return np.maximum(x-quot[np.arange(len(x)),rho,None],0.)

def solve(graph,groups,heat,rho=.8,tol=3e-5,cap=2400):
    if not np.isfinite([rho,tol]).all() or rho<=0 or tol<=0 or type(cap)is not int or cap<1:raise ValueError('invalid ADMM budget')
    seeds,h=validate_handles(graph,groups);m=len(groups);n=graph.shape[0]
    E=graph.copy().astype(float);E.data[:]=1
    if (E!=E.T).nnz or np.any(graph.data<=0) or not np.isfinite(graph.data).all() or np.ptp(graph.data)>1e-8*max(graph.data):raise ValueError('expected symmetric, uniform voxel adjacency')
    L=sparse.csgraph.laplacian(E).tocsr();Q=(L.T@L).tocsr()
    w=np.zeros((n,m))
    for j,seed in enumerate(seeds):w[seed,j]=1
    free=np.setdiff1d(np.arange(n),h);warm=np.asarray(heat,float)
    if warm.shape!=w.shape or not np.isfinite(warm).all() or np.min(warm)<-1e-9 or np.max(abs(warm.sum(1)-1))>1e-9 or not np.allclose(warm[h],w[h],rtol=0,atol=1e-9):raise ValueError('invalid Dirichlet/simplex warm start')
    energy0=float(np.sum((L@warm)**2)/2)
    if not len(free):return w,{'converged':True,'iterations':0,'energy':energy0,'initialEnergy':energy0,'projectedKKT':0.,'history':[]}
    A=Q[free,:][:,free].tocsc();b=Q[free,:][:,h]@w[h]
    S=splu(A+rho*sparse.eye(len(free),format='csc'));z=warm[free].copy();u=np.zeros_like(z);hist=[]
    for it in range(1,cap+1):
        x=S.solve(rho*(z-u)-b);last=z;z=simplex(x+u);u+=x-z
        primal=float(np.max(abs(x-z)));dual=float(rho*np.max(abs(z-last)))
        if it==1 or it%25==0 or max(primal,dual)<=tol:
            grad=A@z+b;pg=float(np.max(abs(z-simplex(z-grad))))
            hist.append([it,primal,dual,pg,rho])
            if max(primal,dual)<=tol and pg<=tol*5:break
            if it%50==0:
                old=rho
                if primal>8*dual and rho<25:rho*=2
                elif dual>8*primal and rho>.025:rho*=.5
                if rho!=old:
                    u*=old/rho
                    S=splu(A+rho*sparse.eye(len(free),format='csc'))
    else:
        raise ValueError(f'BBW_NOT_CONVERGED cap={cap} primal={primal:.3g} dual={dual:.3g} projectedKKT={pg:.3g}, use a higher iteration budget rather than reporting unfinished weights')
    w[free]=z;eng=float(np.sum((L@w)**2)/2)
    if eng>energy0+1e-8 or np.min(w)<0 or np.max(abs(w.sum(1)-1))>1e-10:raise ValueError('infeasible or worse result')
    return w,dict(converged=True,iterations=it,initialEnergy=energy0,energy=eng,primal=primal,dual=dual,projectedKKT=pg,history=hist,handleMax=float(np.max(np.abs(w[h]-warm[h]))),partitionMax=float(np.max(abs(w.sum(1)-1))))
