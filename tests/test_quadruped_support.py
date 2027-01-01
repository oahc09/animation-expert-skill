import unittest
import numpy as np
from tools.quad_landmarks import infer,slices
from tools.quad_template import predict

def box(p0,p1):
    p=np.array([[a,b,c] for a in (p0[0],p1[0]) for b in (p0[1],p1[1]) for c in (p0[2],p1[2])])
    return p[[[0,1,3],[0,3,2],[4,6,7],[4,7,5],[0,4,5],[0,5,1],[2,3,7],[2,7,6],[0,2,6],[0,6,4],[1,5,7],[1,7,3]]].astype(float)

def fixture():
    feet=[box([x-.4,0,z-.5],[x+.4,3,z+.5]) for x in (-2,2) for z in (-4,4)]
    return [*feet,box([-3,2.5,-5],[3,6,5])]

class QuadSupportTests(unittest.TestCase):
    def test_geometry_only_stable_on_reversed_winding_asymmetric_origin_and_uniform_scale(self):
        tri=np.concatenate(fixture());r=infer(tri);shift=np.array([17.,-3.,45.]);s=infer((tri[::-1,::-1]*3.4)+shift)
        self.assertEqual(r['decision'],'CANDIDATE')
        for k in r['landmarks']:np.testing.assert_allclose(s['landmarks'][k],np.array(r['landmarks'][k])*3.4+shift)
        n=infer(tri,forward=-1);np.testing.assert_allclose(n['landmarks']['foreMinus'],r['landmarks']['hindMinus'])
    def test_missing_support_and_merged_apron_do_not_recreate_four_legs(self):
        legs=fixture()
        for tri in [np.concatenate(legs[1:]),np.concatenate([*legs,box([-3,-.1,-5],[3,1,5])])]:
            r=infer(tri);self.assertEqual(r['decision'],'REVIEW');self.assertFalse(r['landmarks'])
            proposal,_=predict(tri);self.assertEqual(proposal['decision'],'REVIEW');self.assertEqual(proposal['nodes'],[])
    def test_open_tube_does_not_supply_a_contact(self):
        # One of the four feet with a missing vertical side cannot form a closed section.
        legs=fixture();legs[0]=legs[0][2:];self.assertEqual(infer(np.concatenate(legs))['decision'],'REVIEW')
