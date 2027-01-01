"""Optional pinned MuJoCo adapter; never mark uninstalled physics as passing."""
import importlib.util,math,unittest
import numpy as np
from tools.articulated_body import checked,xml,handoff,recovery
@unittest.skipUnless(importlib.util.find_spec('mujoco'),'optional original 3D contact model requires the pinned MuJoCo wheel')
class PhysicsTransfer(unittest.TestCase):
 def test_signed_quaternion_angular_velocity_and_static_control(self):
  mj=checked();m=mj.MjModel.from_xml_string(xml());d=mj.MjData(m);q=d.qpos.copy();b=q.copy();b[3:7]=[2**-.5,0,2**-.5,0]
  got,v=handoff(m,q,b,.5);np.testing.assert_allclose(v[3:6],[0,math.pi,0],atol=1e-12)
  b[3:7]*=-1;_,v=handoff(m,got,b,.5);self.assertLess(np.max(abs(v)),1e-12)
  _,v=handoff(m,q,q,.01);self.assertEqual(np.count_nonzero(v),0)
  with self.assertRaises(ValueError):handoff(m,q,q,0)
 def test_free_root_without_motor_joints_and_velocity_bridge(self):
  mj=checked();m=mj.MjModel.from_xml_string('<mujoco><worldbody><body><freejoint/><geom type="sphere" size=".1"/></body></worldbody></mujoco>');d=mj.MjData(m);q=d.qpos.copy();b=q.copy();b[0]=3;v=np.array([.2,.3,-.1,.4,0,0])
  np.testing.assert_allclose(recovery(m,q,b,0,v),q);np.testing.assert_allclose(recovery(m,q,b,1,v),b)
  _,observed=handoff(m,q,recovery(m,q,b,1e-6,v),1e-6);np.testing.assert_allclose(observed,v,atol=1e-5)
