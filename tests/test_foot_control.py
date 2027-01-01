import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from tools.foot_control import swing,target_knee,local_swing

class FootControlTests(unittest.TestCase):
    def test_reachable_chain_with_two_lengths_and_infeasible_control(self):
        h=np.array([0.,0.,0.]);k=np.array([1.,0.,0.]);f=np.array([1.,1.,0.]);pole=np.array([0.,0.,1.])
        for a,expected in [(np.array([1.,.5,.25]),False),(np.array([4.,0.,1.]),True)]:
            knee,anchor,limited=target_knee(h,k,f,a,pole);self.assertEqual(limited,expected)
            self.assertAlmostEqual(np.linalg.norm(knee-h),1);self.assertAlmostEqual(np.linalg.norm(knee-anchor),1)
        with self.assertRaises(ValueError):target_knee(h,k,f,h,pole)
    def test_halfturn_and_parent_frame(self):
        x=np.array([1.,0,0]);y=-x;np.testing.assert_allclose(swing(x,y).apply(x),y,atol=1e-12)
        p=Rotation.from_euler('y',45,degrees=True);m=np.eye(4);m[:3,:3]=p.as_matrix()*2
        q=local_swing(m,[0,0,0,1],swing(p.apply(x),y))
        np.testing.assert_allclose((p*Rotation.from_quat(q)).apply(x),y,atol=1e-12)
        m[1,1]*=2
        with self.assertRaises(ValueError):local_swing(m,[0,0,0,1],swing(x,y))
