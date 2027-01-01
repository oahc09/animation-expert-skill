from math import atan2,degrees
import unittest
from tools.spine_constraint import solve,solve_axis
from tools.rig_import import InputError
class SourceConstraints(unittest.TestCase):
 def test_separate_axes_shortest_direction_offsets_and_reflection(self):
  cfg=dict(weights=[.25,.75,0,0,0,0],offset=[2,-3,0,0,0,0]);a=(1,0,0,1,1,2);b=(0,-2,3,0,8,13)
  self.assertEqual(solve_axis(a,b,cfg),(1.,0.,0.,1.,4.25,14.75))
  cfg['weights']=[0]*6;self.assertIs(solve_axis(a,b,cfg),a)
 def test_nested_replay_and_conflicting_writes(self):
  from tools.rig_import import affine
  d={'skeleton':{'spine':'4.2.22'},'bones':[{'name':'root'},{'name':'hand','parent':'root','rotation':170},{'name':'finger','parent':'hand','x':5},{'name':'guide','parent':'root','rotation':-170,'x':12}]}
  c=dict(name='follow',target='guide',bones=['hand'],mixRotate=.5,mixX=0,mixScaleX=0,mixShearY=0)
  w,t,ev=solve(d,[c]);self.assertAlmostEqual(abs(degrees(atan2(w['hand'][2],w['hand'][0]))),180);self.assertAlmostEqual(w['finger'][4],-5);self.assertEqual(t[0]['propagated'],['finger'])
  with self.assertRaisesRegex(InputError,'ambiguous writers'):solve(d,[c,{**c,'name':'second'}])
  w2,t,ev=solve(d,[{**c,'name':'second','order':2},c]);self.assertEqual(len(ev),1);self.assertEqual(ev[0]['previousWriter'],'follow');self.assertAlmostEqual(abs(degrees(atan2(w2['hand'][2],w2['hand'][0]))),175)
  with self.assertRaisesRegex(InputError,'target depends'):solve(d,[{**c,'target':'finger'}])
  with self.assertRaisesRegex(InputError,'world/absolute'):solve(d,[{**c,'relative':True}])
