"""Use independent tiny geometries; never substitute fixture motion for the licensed production evidence."""
import unittest
import numpy as np
from scipy.spatial.transform import Rotation as R
from tools.retarget_library import warp,limb_plane,turn,copy_rotation,INTENT,BANK,HOLD
class RetargetTests(unittest.TestCase):
 def test_warp_is_a_bounded_position_offset_not_an_increment(self):
  src=np.array([[i/8,.3,2.] for i in range(12)])
  w,r=warp(src,src[8]+[.09,0,.12],2,8,.10);off=w-src
  np.testing.assert_allclose(off[:3],0);np.testing.assert_allclose(off[8:],np.tile([.06,0,.08],(4,1)));self.assertAlmostEqual(r,.05)
  np.testing.assert_allclose(off[5],[.03,0,.04]);self.assertTrue(np.all(np.diff(off[:,2])>=-1e-14))
  for bad in [(4,4),(8,2),(-1,4),(3,12)]:
   with self.assertRaises(ValueError):warp(src,src[4],*bad)
  with self.assertRaises(ValueError):warp(src,[0,np.nan,0],1,4)
 def test_rest_and_changed_orientation(self):
  source=R.from_euler('xyz',[30,-47,11],degrees=True);target=R.from_euler('xyz',[-65,12,88],degrees=True);twist=R.from_euler('y',42,degrees=True)
  self.assertLess((copy_rotation(source,source,target).inv()*target).magnitude(),1e-12)
  self.assertLess((copy_rotation(twist*source,source,target).inv()*twist*target).magnitude(),1e-12)
  self.assertGreater((target.inv()*source).magnitude(),1)
 def test_limb_clamp_and_collinear(self):
  hip=np.zeros(3);knee=np.array([0,-.4,0]);ank=np.array([0,-.8,0])
  for goal in [np.array([.2,-.5,.03]),np.array([0,-1.5,0]),np.array([0,-.5,0])]:
   k,a,res=limb_plane(hip,knee,ank,goal)
   self.assertAlmostEqual(np.linalg.norm(k-hip),.4);self.assertAlmostEqual(np.linalg.norm(k-a),.4);self.assertAlmostEqual(np.linalg.norm(a-goal),res)
   if goal[1]<-1:self.assertGreater(res,.69)
   else:self.assertLess(res,1e-9)
  with self.assertRaises(ValueError):limb_plane(hip,hip,ank,knee)
 def test_opposite_vectors_and_bank(self):
  v=np.array([1.,0,0]);np.testing.assert_allclose(turn(v,-v).apply(v),-v,atol=1e-12)
  with self.assertRaises(ValueError):turn(v,np.zeros(3))
  self.assertEqual(set(INTENT),set(BANK)|set(HOLD));self.assertFalse(set(BANK)&set(HOLD));self.assertNotEqual(INTENT['Swim_Idle_Loop'],INTENT['Idle_Loop'])
