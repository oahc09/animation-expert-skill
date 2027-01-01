import unittest
import numpy as np
from tools.planar_binding import Mesh,raster_mesh
from tools.planar_deform import mls,mvc,laplacian_edit,surface,safeguard,path_min_area_ratio

class PlanarDeformTests(unittest.TestCase):
    def setUp(self):
        self.p=np.array([[0.,0],[2,0],[2,2],[0,2]])
        self.q=np.array([[0.,0],[1,0],[.5,.5],[2,2],[.5,1.7]])
        self.mesh=raster_mesh(np.ones((2,2),bool))
    def test_mls_models_have_distinct_invariants(self):
        p,x=self.p,self.q;r=np.array([[0.,1],[-1,0]]);t=[3,-5]
        for m in ['affine','similarity','rigid']:np.testing.assert_allclose(mls(x,p,p@r+t,m),x@r+t,atol=1e-12)
        shear=np.array([[1,1.3],[.2,1.]])
        np.testing.assert_allclose(mls(x,p,p@shear+t),x@shear+t,atol=1e-12)
        np.testing.assert_allclose(mls(x,p,p@(2*r)+t,'similarity'),x@(2*r)+t,atol=1e-12)
        self.assertGreater(np.linalg.norm(mls(x,p,p@(2*r)+t,'rigid')-(x@(2*r)+t)),.2)
        with self.assertRaisesRegex(ValueError,'collinear'):mls(x,[[0,0],[1,0],[2,0]],[[0,0],[1,0],[2,0]])
    def test_mvc_linear_precision_boundary_and_nonconvex(self):
        p,x=self.p,self.q;A=np.array([[1.,.4],[.2,2.1]]);target=p@A+[8,1]
        for order in [[0,1,2,3],[3,2,1,0]]:
            np.testing.assert_allclose(mvc(x,p[order],target[order]),x@A+[8,1],atol=1e-12)
        with self.assertRaisesRegex(ValueError,'outside'):mvc([[17,0]],p,p)
        with self.assertRaisesRegex(ValueError,'convex'):mvc(x,p[[0,2,1,3]],p)
    def test_exact_laplacian_translation(self):
        m=self.mesh;v=laplacian_edit(m,[0,5],m.points[[0,5]]+[1.3,9.8])
        np.testing.assert_allclose(v,m.points+[1.3,9.8],atol=1e-10)
    def test_nonlocal_overlap_with_strictly_positive_orientations(self):
        m=Mesh([[0,0],[2,0],[0,2],[4,0],[6,0],[4,2]],np.array([[0,1,2],[3,4,5]]))
        tgt=m.points.copy();tgt[3:]-=[4,0]
        s=surface(m,tgt);self.assertEqual(s['nonpositiveFaces'],0);self.assertEqual(s['overlapPairs'],[[0,1]])
        self.assertAlmostEqual(s['maxOverlapAreaPx2'],2)
        v,r=safeguard(m,tgt,[3,4,5]);self.assertEqual(r['step'],.5);self.assertEqual(r['status'],'PARTIAL_STEP_NOT_EXACT')
        self.assertAlmostEqual(r['anchorResidualPx'],2);self.assertEqual(r['accepted']['overlapPairs'],[])
        _,r=safeguard(m,tgt,[3],max_halvings=0);self.assertEqual(r['status'],'NO_VALID_TESTED_STEP')
    def test_endpoint_only_sign_misses_singular_midpoint(self):
        m=self.mesh;to=-m.points
        self.assertEqual(surface(m,to)['nonpositiveFaces'],0)
        self.assertAlmostEqual(path_min_area_ratio(m,to),0)
        _,r=safeguard(m,to,[0,1,2]);self.assertAlmostEqual(r['step'],.25)
        self.assertGreater(r['pathMinAreaRatio'],0);self.assertGreater(r['anchorResidualPx'],0)
    def test_shared_edges_not_overlaps(self):
        self.assertEqual(surface(self.mesh,self.mesh.points)['overlapPairs'],[])
