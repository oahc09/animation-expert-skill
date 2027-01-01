import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from tools.learned_infill import fit,align,angles,spline,nearest

class ConditionalModelTests(unittest.TestCase):
    def setUp(self):
        t=np.linspace(-1,1,11);self.windows=[]
        for alpha in np.linspace(-.7,.7,30):
            v=np.stack([t+alpha*t*t,t*.4+alpha*np.sin(t)],axis=1)
            q=Rotation.from_rotvec(np.stack([v*0,v,v*0],axis=-1).reshape(-1,3)).as_quat().reshape(11,2,4)
            self.windows.append(align(q))
        self.model=fit(self.windows,rank=8);self.v=self.windows[5].copy()
        self.keep=np.ones((11,2),bool);self.keep[2:9,0]=False
    def test_mask_direction_no_hidden_access_or_drift(self):
        hidden=self.v.copy();hidden[~self.keep]=np.nan
        for fn in [self.model.predict,spline,lambda v,k:nearest(v,k,self.windows)]:
            p=fn(hidden,self.keep);self.assertTrue(np.isfinite(p).all())
            np.testing.assert_array_equal(p[self.keep],self.v[self.keep])
            poison=hidden.copy();poison[~self.keep]=777
            np.testing.assert_array_equal(p,fn(poison,self.keep))
    def test_posterior_seed_and_strict_observation(self):
        one=self.model.predict(self.v,self.keep,seed=12,diversity=1);two=self.model.predict(self.v,self.keep,seed=12,diversity=1)
        np.testing.assert_array_equal(one,two);self.assertGreater(angles(one,self.model.predict(self.v,self.keep,seed=13,diversity=1)).max(),.001)
        bad=self.v.copy();bad[0,0]=np.nan
        with self.assertRaises(ValueError):self.model.predict(bad,self.keep)
    def test_training_data_matters(self):
        result=self.model.predict(self.v,self.keep)
        scrambled=fit(np.asarray(self.windows)[:,[3,6,1,8,4,0,2,10,9,7,5]],rank=8)
        self.assertGreater(angles(result,scrambled.predict(self.v,self.keep)).max(),1)
