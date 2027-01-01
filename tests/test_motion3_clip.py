import unittest
from tools.motion3_clip import compile_clip,constrain,write_parameter,cubic
def doc(values,segments,points,restricted=False):
 return {'Version':3,'Meta':{'Duration':1,'AreBeziersRestricted':restricted,'CurveCount':1,'TotalSegmentCount':segments,'TotalPointCount':points},'Curves':[{'Target':'Parameter','Id':'jaw','Segments':values}]}
class Motion3Tests(unittest.TestCase):
 def test_asymmetric_bezier_is_time_inverted(self):
  v=[0,0,1,.04,0,.31,1,1,1];exact=compile_clip(doc(v,1,4))[('Parameter','jaw')];uniform=compile_clip(doc(v,1,4,True))[('Parameter','jaw')]
  for i in range(101):
   u=i/100;t=cubic(0,.04,.31,1,u)
   self.assertAlmostEqual(exact.sample(t),3*u*u-2*u*u*u,places=12)
  self.assertGreater(abs(uniform.sample(.25)-exact.sample(.25)),.15)
 def test_step_boundary_and_negative_time(self):
  c=compile_clip(doc([0,2,2,.25,3,3,.5,4,0,1,6],3,4))[('Parameter','jaw')]
  self.assertEqual([c.sample(t) for t in [-1,0,.249,.25,.499,.5,.75,1,2]],[2,2,2,4,4,4,5,6,6])
 def test_clip_is_not_the_parameter_domain(self):
  self.assertEqual(write_parameter(0,3,.5,0,1),.5);self.assertEqual(write_parameter(0,3,.5,0,1,mode='motion'),1)
  self.assertEqual([constrain(v,-1,1,True) for v in (-5,-3,-1,1,3,5)],[1,1,-1,1,-1,-1])
  self.assertEqual(constrain(123,3,3,True),3)
  with self.assertRaises(ValueError):constrain(0,1,-1)
 def test_wrong_authored_counts_and_partial_segments_refuse(self):
  for d in [doc([0,0,1,.2,1],1,4),doc([0,0,0,1,2],2,2)]:
   with self.assertRaises(ValueError):compile_clip(d)

 def test_missing_domain_not_guessed(self):
  from tools.motion3_clip import sample_parameters
  d=doc([0,0,0,1,3],1,2);d['Curves'].append({'Target':'PartOpacity','Id':'cloth','Segments':[0,1]});d['Meta'].update(CurveCount=2,TotalPointCount=3)
  c=compile_clip(d);self.assertEqual(sample_parameters(c,1,{},1),{'parameters':{},'unbound':['jaw'],'otherTargetsNotApplied':[['PartOpacity','cloth']]})
  self.assertEqual(sample_parameters(c,1,{'jaw':{'value':0,'min':0,'max':1}},.5)['parameters']['jaw'],1)
