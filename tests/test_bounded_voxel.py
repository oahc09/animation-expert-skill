import unittest
import numpy as np
from scipy import sparse
from scipy.optimize import minimize
from scipy.sparse.linalg import spsolve
from tools.bounded_voxel import solve,simplex
from tools.volumetric_binding import voxel_graph

class BoundedVoxelTests(unittest.TestCase):
    def setupGraph(self):
        cells,G=voxel_graph(np.ones((4,3,2),bool),np.ones(3));groups=[[0,1],[8,9],[22,23]]
        fixed=sum(groups,[]);free=np.setdiff1d(np.arange(len(cells)),fixed)
        warm=np.zeros((len(cells),3))
        for j,g in enumerate(groups):warm[g,j]=1
        L=sparse.csgraph.laplacian(G).tocsr()
        warm[free]=spsolve(L[free][:,free].tocsc(),-L[free][:,fixed]@warm[fixed])
        return G,groups,free,warm,L
    def test_independent_dense_constrained_optimum(self):
        G,g,free,warm,L=self.setupGraph()
        w,record=solve(G,g,warm,tol=5e-7,cap=3000);self.assertTrue(record['converged'])
        # Independent SLSQP elimination, no ADMM projection or sparse normal equation reuse.
        def expand(x):
            y=x.reshape(-1,2);v=warm.copy();v[free]=np.c_[y,1-y.sum(1)];return v
        def objective(x):
            residual=L@expand(x);grad=(L.T@residual)[free]
            return (residual**2).sum()/2,(grad[:,:2]-grad[:,[2]]).ravel()
        r=minimize(objective,warm[free,:2].ravel(),jac=True,method='SLSQP',bounds=[(0,1)]*(2*len(free)),constraints={'type':'ineq','fun':lambda x:1-x.reshape(-1,2).sum(1)},options={'ftol':1e-12,'maxiter':500})
        self.assertTrue(r.success,r.message);self.assertLess(np.max(abs(w-expand(r.x))),2e-5);self.assertLess(abs(record['energy']-r.fun),1e-7)
    def test_bounds_failure_and_components(self):
        G,g,f,h,L=self.setupGraph()
        with self.assertRaisesRegex(ValueError,'BBW_NOT_CONVERGED'):solve(G,g,h,tol=1e-9,cap=1)
        with self.assertRaisesRegex(ValueError,'seed'):solve(G,[g[0],g[0]],h[:,:2])
        absent=G.copy();absent[0]=0;absent[:,0]=0;absent.eliminate_zeros()
        with self.assertRaisesRegex(ValueError,'no handle'):solve(absent,[g[1],g[2]],h[:,:2])
    def test_projection_not_renormalization(self):
        v=simplex([[1,.5,-2],[.3,.3,.3]])
        np.testing.assert_allclose(v,[[.75,.25,0],[1/3]*3])
