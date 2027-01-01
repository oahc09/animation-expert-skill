import copy,unittest
from tools.rig_control_layout import export
class Roles(unittest.TestCase):
    def setUp(self):
        self.nodes=[dict(id='hip',world=[0,1,0]),dict(id='knee',world=[1,.5,0]),dict(id='goal',world=[1,0,0])]
        self.r=dict(decision='CANDIDATE',priorFamily='F',nodes=self.nodes);self.l=dict(family='F',roles={'hip':dict(role='deform',parent=None),'knee':dict(role='deform',parent='hip'),'goal':dict(role='control',parent=None,targetFor='knee')})
    def test_separate_goal_and_local_hierarchy(self):
        g=export(self.r,self.l,'F')['nodes'];self.assertEqual(g[0]['children'],[1,3]);self.assertEqual(g[1]['children'],[2]);self.assertEqual(g[2]['translation'],[1,-.5,0]);self.assertEqual(g[3]['translation'],[1,0,0])
    def test_invalid_rejected(self):
        for k,field,v in [('knee','parent','knee'),('knee','parent','goal'),('goal','parent','knee'),('goal','targetFor','goal'),('goal','targetFor','missing')]:
            l=copy.deepcopy(self.l);l['roles'][k][field]=v
            with self.subTest(k=k,field=field,v=v),self.assertRaises(ValueError):export(self.r,l,'F')
        with self.assertRaises(ValueError):export(self.r,self.l,'other')
