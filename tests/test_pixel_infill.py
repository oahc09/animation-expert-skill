import unittest
import numpy as np
from tools.pixel_infill import predict

class PixelInfillTests(unittest.TestCase):
    def test_locked_endpoints_and_explicit_hard_cut(self):
        a=np.zeros((42,50,3),'uint8');b=a.copy();b[:,:,1]=225
        for t,img in [(0,a),(1,b)]:
            output,confidence,_=predict(a,b,t);np.testing.assert_array_equal(output,img);self.assertTrue((confidence==1).all())
        new,c,_=predict(a,b,.45,cut=True);np.testing.assert_array_equal(new,a);self.assertFalse(c.any())
        with self.assertRaises(ValueError):predict(a,b,-.2)
    def test_bidirectional_time_reversal(self):
        rng=np.random.default_rng(117);a=rng.integers(0,255,(64,88,3),'uint8');b=np.roll(a,4,axis=1)
        forward,p,_=predict(a,b,.5);backward,_,_=predict(b,a,.5)
        self.assertLessEqual(np.abs(forward.astype(float)-backward).max(),1)
        self.assertTrue(np.isfinite(p).all());self.assertGreater(p[12:-12,12:-12].mean(),.75)
