import unittest
import numpy as np
from tools.calibrated_sections import calibrate,apply
def fixture(scale):
    nodes=[]
    def put(k,p,v):nodes.append(dict(id=k,parent=p,world=(np.array(v)*scale).tolist(),localRestTranslation=[]))
    put('pelvis',None,[0,3,1]);put('chest','pelvis',[0,3,4])
    for k,z,parent in [('fore',4,'chest'),('hind',0,'pelvis')]:
        for s,x in [('Plus',1),('Minus',-1)]:
            put(k+s+'Upper',parent,[x,3,z]);put(k+s+'Bend',k+s+'Upper',[x,2,z]);put(k+s+'Tip',k+s+'Bend',[x,0,z])
    return dict(decision='CANDIDATE',nodes=nodes)
class Calibration(unittest.TestCase):
    def test_donor_size_change_and_lock(self):
        a=fixture(1);p=calibrate(a,{'forePlusBend':[1,2.25,4.5]},'F');b=fixture(2)
        c=apply(b,p,'F');r=next(v for v in c['nodes'] if v['id']=='forePlusBend');self.assertEqual(r['world'],[2,4.5,9])
        self.assertEqual(r['localRestTranslation'],[0,-1.5,1]);self.assertEqual(next(v for v in b['nodes'] if v['id']=='forePlusBend')['world'],[2,4,8])
        d=apply(b,p,'F',{'forePlusBend':[2,4.1,8]});self.assertEqual(next(v for v in d['nodes'] if v['id']=='forePlusBend')['world'],[2,4.1,8])
        self.assertAlmostEqual(next(v for v in d['nodes'] if v['id']=='forePlusTip')['localRestTranslation'][1],-4.1)
    def test_undefined_unsupported_rejected(self):
        a=fixture(1);p=calibrate(a,{'pelvis':[0,3,1]},'F')
        with self.assertRaises(ValueError):apply(a,p,'unknown')
        with self.assertRaises(ValueError):apply(a,p,'F',{'pelvis':[0,float('inf'),1]})
        with self.assertRaises(ValueError):apply(a,p,'F',{'forePlusBend':[1,3,4]})
        self.assertEqual(apply({'decision':'REVIEW','nodes':[]},p,'F')['nodes'],[])
