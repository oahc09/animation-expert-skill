import unittest
import numpy as np
from scipy.spatial.transform import Rotation as R
from tools.inertial_pose import Transition,delta

class RotationContinuity(unittest.TestCase):
    def test_noncommuting_motion_preserves_visible_angular_velocity(self):
        rng=np.random.default_rng(248);n=21
        a=R.random(n,random_state=rng);b=R.random(n,random_state=rng);sv=rng.normal(size=(n,3));tv=rng.normal(size=(n,3))
        p=rng.normal(size=(n,3));s=np.ones_like(p);z=np.zeros_like(p);h=1e-6
        def dst(t):return (z,(R.from_rotvec(tv*t)*b).as_quat(),s)
        src=(p,a.as_quat(),s)
        trans=Transition(src,(p,sv,z),dst(0),(z,tv,z))
        first=trans.evaluate(0,dst(0));next_=trans.evaluate(h,dst(h));v,w,ds=delta(first,next_,h)
        self.assertLess(np.max(np.abs((R.from_quat(first[1])*a.inv()).as_rotvec())),1e-10)
        self.assertLess(np.max(np.abs(w-sv)),.0006);self.assertLess(np.max(np.abs(v-p)),.0006)
        # The scalar 'sv-tv' shortcut is not the correct tangent when source & target rotations differ.
        trans.dr=sv-tv;wrong=trans.evaluate(h,dst(h))
        self.assertGreater(np.max(np.abs(delta(first,wrong,h)[1]-sv)),1.)
    def test_sign_branch_small_angle_and_antipodal_quaternions(self):
        q=np.array([[0,0,0,1.],[1.,0,0,0],[1e-13,0,0,1.]])
        z=np.zeros((3,3));s=np.ones_like(z);d=(z,q,s);dst=(z,-q,s);v=(z,z,z)
        t=Transition(d,v,dst,v);np.testing.assert_allclose(t.r,0,atol=1e-12)
        out=t.evaluate(.12,dst);self.assertTrue(np.all(np.isfinite(out[1])))
        with self.assertRaises(ValueError):t.evaluate(-.01,dst)
