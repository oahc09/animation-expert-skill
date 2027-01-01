import unittest
import numpy as np
from tools.garment_transfer import transfer,project

class OpenLayerTests(unittest.TestCase):
    def setUp(self):
        t=np.array([[0,0,0],[2,0,0],[0,2,0.]])
        self.v=np.r_[t,t+[0,0,.1]];self.f=[[0,1,2],[3,4,5]];self.w=[[1,0],[0,1],[0,1]]+[[0,1]]*3
    def test_open_plate_and_closer_wrong_layer(self):
        q=[[.5,.5,.08]];common=(q,self.v,self.f,self.w,['skin','lining'])
        self.assertEqual(transfer(*common,[['skin','lining']],1)[0]['triangle'],1)
        x=transfer(*common,[['skin']],1)[0];np.testing.assert_allclose(x['weights'],[.5,.5]);self.assertEqual(x['triangle'],0)
    def test_missing_or_too_far_and_genuinely_ambiguous(self):
        q=[[.5,.5,.05]];common=(q,self.v,self.f,self.w,['skin','lining'])
        self.assertEqual(transfer(*common,[['missing']],1)[0]['status'],'NO_DONOR')
        self.assertEqual(transfer(*common,[['skin']],.001)[0]['status'],'OUTSIDE_REACH')
        self.assertEqual(transfer(*common,[['skin','lining']],1)[0]['status'],'AMBIGUOUS_BIND')
    def test_finite_segment_not_unbounded_projection_and_reject_bad_weights(self):
        dist,b=project([2,2,0],self.v[np.array(self.f)]);self.assertAlmostEqual(dist[0],np.sqrt(2));np.testing.assert_allclose(b[0],[0,.5,.5])
        with self.assertRaises(ValueError):transfer([[0,0,0]],self.v,self.f,[[0,0]]*6,['a','b'],[['a']],1)
