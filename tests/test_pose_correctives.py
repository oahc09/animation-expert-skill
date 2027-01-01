import unittest,numpy as np
from tools.pose_correctives import bake,apply
class PoseCorrectiveTests(unittest.TestCase):
    def setUp(self):
        self.p=np.array([[0.,0.],[3.,1.]]);self.frame=np.zeros(2)
        self.samples={(a,b):(self.p,self.p+[[0,0],[np.sin(np.radians(a/2))**2,np.sin(np.radians(b/2))**2]],self.frame) for a in (-60,0,60) for b in (-60,0,60)}
    def test_signed_key_and_sparse_roundtrip(self):
        tab=bake([-60,0,60],[-60,0,60],self.samples,tolerance=.001,coordinates='bend-deficit-degrees')
        self.assertEqual(tab['indices'],[1]);out,s=apply(tab,[-30,30],self.p,self.frame);self.assertEqual(s,'APPLIED')
        np.testing.assert_array_equal(out[0],self.p[0]);np.testing.assert_allclose(out[1]-self.p[1],np.sin(np.radians(15))**2,atol=1e-6)
        ref=bake([-60,0,60],[-60,0,60],self.samples,tolerance=.001)
        naive,_=apply(ref,[-30,30],self.p,self.frame);self.assertGreater(np.linalg.norm(naive-out),.06)
    def test_no_extrapolation_or_silent_missing_corner(self):
        tab=bake([-60,0,60],[-60,0,60],self.samples,tolerance=0);v,code=apply(tab,[88,0],self.p,self.frame)
        self.assertEqual(code,'OUTSIDE_AUTHORED_RANGE');np.testing.assert_array_equal(v,self.p)
        self.samples.pop((-60,60))
        with self.assertRaises(ValueError):bake([-60,0,60],[-60,0,60],self.samples,tolerance=0)
        with self.assertRaises(ValueError):bake([-60,60],[-60,60],self.samples,tolerance=0,coordinates='bend-deficit-degrees')

    def test_malformed_table_is_not_ignored_for_empty_or_outside_pose(self):
        import copy
        tab=bake([-60,0,60],[-60,0,60],self.samples,tolerance=0)
        for key,value in [('axisX',[0,0,60]),('axisY',[float('nan'),0,60]),('indices',[1.25]),('indices',[1,1]),('scale',0),('coordinates','typo'),('cornersI16',[])]:
            bad=copy.deepcopy(tab);bad[key]=value
            with self.assertRaises(ValueError):apply(bad,[999,0],self.p,self.frame)
        blank=bake([-60,0,60],[-60,0,60],self.samples,tolerance=20)
        self.assertEqual(apply(blank,[0,0],self.p,self.frame)[1],'NO_OFFSETS')
        blank['cornersI16']=[]
        with self.assertRaises(ValueError):apply(blank,[0,0],self.p,self.frame)

    def test_signed_intervals_preserve_asymmetric_art(self):
        for (a,b),(p,t,r) in self.samples.items():
            if a<0:t[1,0]=p[1,0]-(t[1,0]-p[1,0])*2
        tab=bake([-60,0,60],[-60,0,60],self.samples,tolerance=.001,coordinates='bend-deficit-degrees')
        L,_=apply(tab,[-30,30],self.p,self.frame);R,_=apply(tab,[30,30],self.p,self.frame)
        self.assertAlmostEqual(L[1,0]-3,-2*(R[1,0]-3),places=5)
