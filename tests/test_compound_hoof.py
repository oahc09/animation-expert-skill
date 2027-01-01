import unittest
import numpy as np
from tests.test_quadruped_support import box,fixture
from tools.compound_hoof import supports,predict
from tools.quad_sections import stable_supports,predict as original

class SplitToes(unittest.TestCase):
    @staticmethod
    def split(y0=.55,y1=.59,offset=.44):
        return [box([x+offset,y0,z-.13],[x+offset+.055,y1,z-.07]) for x in (-2,2) for z in (-4,4)]
    def test_optional_method_preserves_ordinary_shape_and_rejects_missing(self):
        f=fixture();t=np.concatenate(f);self.assertEqual(original(t),predict(t))
        self.assertEqual(predict(np.concatenate(f[1:]))['decision'],'REVIEW')
    def test_bracketed_compound_footprint_does_not_discard_persistent_or_remote_components(self):
        f=fixture();t=np.concatenate(f+self.split());self.assertEqual(stable_supports(t)['decision'],'REVIEW')
        self.assertEqual(supports(t)['decision'],'CANDIDATE')
        self.assertEqual(supports(np.concatenate(f+self.split(.1,.9)))['decision'],'REVIEW')
        self.assertEqual(supports(np.concatenate(f+self.split(offset=1.0)))['decision'],'REVIEW')
