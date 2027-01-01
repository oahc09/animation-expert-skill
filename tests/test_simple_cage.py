import unittest
import numpy as np
from tools.simple_cage import weights,apply

class ConcaveCageTests(unittest.TestCase):
    def test_negative_weights_not_clamped_affine_and_boundary(self):
        c=np.array([[0.,0.],[4,0],[4,4],[3,4],[3,1],[1,1],[1,4],[0,4]])
        pts=np.array([[.5,3.5],[3.5,3.5],[2,.5],[.5,1.5],[1,2],[3,1]])
        a=np.array([[1.25,.3],[-.15,.8]]);target=c@a+[7,-3]
        for order in [range(len(c)),range(len(c)-1,-1,-1)]:
            p=c[order];w=weights(pts,p);self.assertLess(w.min(),-.005)
            np.testing.assert_allclose(apply(w,p,target[order]),pts@a+[7,-3],atol=5e-12)
            self.assertEqual(np.count_nonzero(w[-1]),1);self.assertEqual(np.count_nonzero(w[-2]),2)
        with self.assertRaisesRegex(ValueError,'outside'):weights([[2,2]],c)
        with self.assertRaises(ValueError):apply(w,p,p[::-1])
        with self.assertRaisesRegex(ValueError,'simple'):weights([[0,0]],[[0,0],[2,2],[0,2],[2,0]])
