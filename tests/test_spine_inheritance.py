import unittest,math
from tools.rig_import import setup,InputError

class SourceFrames(unittest.TestCase):
 def sample(self,mode,root=None,child=None):
  root={'name':'body','x':10,'y':20,'rotation':90,'scaleX':-2,'scaleY':3,**(root or {})}
  child={'name':'ear','parent':'body','x':3,'rotation':0,'inherit':mode,**(child or {})}
  return setup({'skeleton':{'spine':'4.2.22'},'bones':[child,root]},'spine42',[])['world']['ear']
 def near(self,a,b):
  for x,y in zip(a,b):self.assertAlmostEqual(x,y,places=9)
 def test_tangent_not_generic_parent_orthogonalization(self):
  # Child X at 45 degrees: normalized parent-transformed vector is (-3,-2)/sqrt13.
  for mode,parity in [('noScale',-1),('noScaleOrReflection',1)]:
   m=self.sample(mode,child={'rotation':45});u,v=-3/math.sqrt(13),-2/math.sqrt(13)
   self.near(m,(u,-v*parity,v,u*parity,10,14))
 def test_translation_only_unsigned_stretch_and_double_reflection(self):
  self.near(self.sample('onlyTranslation'),(1,0,0,1,10,14))
  self.near(self.sample('noRotationOrReflection'),(3,0,0,2,10,14))
  self.near(self.sample('normal',root={'scaleX':1,'scaleY':1}),(0,-1,1,0,10,23))
  self.near(self.sample('noScale',root={'scaleY':-3}),(0,1,-1,0,10,14))
  self.near(self.sample('noScale',root={'scaleY':-3},child={'scaleX':-1}),(0,1,1,0,10,14))
 def test_bad_axis_diagnostic_containing_bone_name(self):
  for mode in ('noScale','noScaleOrReflection','noRotationOrReflection'):
   with self.assertRaisesRegex(InputError,'/bones/0/inherit: ear'):self.sample(mode,root={'scaleX':1e-8})
  with self.assertRaisesRegex(InputError,'/bones/0/inherit'):self.sample('wrong')
