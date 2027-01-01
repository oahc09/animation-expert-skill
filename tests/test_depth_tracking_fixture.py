import unittest,numpy as np
from tools.depth_tracking_fixture import paint
class DepthFixture(unittest.TestCase):
 def test_depth_crosses_inside_overlap(self):
  t=np.array([[[0,0],[8,0],[0,8]]]*2);z=np.array([[0,8,0],[3,3,3]])
  a,f,d=paint(t,z,[[255,0,0],[0,0,255]],10,10,tile=3)
  self.assertEqual((f[1,1],f[1,6],f[9,9]),(1,0,-1));self.assertEqual((d[1,1],d[1,6]),(3,6));self.assertEqual(a[1,6].tolist(),[255,0,0])
 def test_ray_agrees_on_clipped_and_degenerate_triangles(self):
  from tools.visible_tracks_case import surface_ray
  rng=np.random.default_rng(131);t=rng.uniform(-6,22,(20,3,2));z=rng.normal(size=(20,3));t[3]=0
  a,f,d=paint(t,z,np.zeros((20,3)),16,17)
  for y in range(17):
   for x in range(16):
    k,_,v=surface_ray(t,z,np.array([x,y]));self.assertEqual(f[y,x],-1 if k is None else k)
    if k is not None:self.assertAlmostEqual(v,d[y,x],places=12)
