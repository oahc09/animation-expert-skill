import unittest
import numpy as np
from tools.skin_palette import canonical,choose,pack,point


class SkinPaletteTests(unittest.TestCase):
    def test_hand_example_and_normalization_residual(self):
        p=np.array([[[1,0,2],[0,1,0]],[[1,0,0],[0,1,2]]]);r=[(0,1,1,0),(1,1,1,0)]
        np.testing.assert_allclose(point(canonical(r,2),p),[2,1])
        for k in (2,4,8):
            enc=pack(r,k,2)
            np.testing.assert_array_equal(enc[:,1].sum(),255)
            np.testing.assert_array_equal(enc[:2,1],[128,127])
            np.testing.assert_allclose(point(enc,p,True),[1+256/255,254/255])
        self.assertEqual(choose(r,[p],.0001)['path'],'CPU_FULL')
        self.assertEqual(choose(r,[p],.01)['width'],2)

    def test_duplicates_with_different_local_points(self):
        p=np.array([[[2,0,7],[0,-1,3]],[[1,0,0],[0,1,0]]])
        rows=[(0,.1,1,2),(0,.4,3,4),(1,.5,-2,0)]
        expected=.1*(p[0]@[1,2,1])+.4*(p[0]@[3,4,1])+.5*(p[1]@[-2,0,1])
        np.testing.assert_allclose(point(canonical(rows,2),p),expected)
        np.testing.assert_array_equal(pack(rows,2,2),pack(list(reversed(rows)),2,2))

    def test_layout_and_invalid_influences(self):
        with self.assertRaisesRegex(ValueError,'zero'):pack([(0,0,0,0)],2,1)
        with self.assertRaisesRegex(ValueError,'out-of-range'):pack([(1,1,0,0)],2,1)
        with self.assertRaisesRegex(ValueError,'invalid'):pack([(0,-1,0,0)],2,1)
        with self.assertRaisesRegex(ValueError,'invalid'):pack([(0,1,np.nan,0)],2,1)
        with self.assertRaisesRegex(ValueError,'width'):pack([(0,1,0,0)],3,1)
        with self.assertRaisesRegex(ValueError,'layout'):choose([(0,1,0,0)],[np.ones((1,2,3)),np.ones((2,2,3))],1)

    def test_holdout_pose_changes_selection(self):
        rest=np.tile([[1,0,0],[0,1,0]],(4,1,1)); bend=rest.copy();bend[3,0,2]=25
        rows=[(i,1.,0.,0.) for i in range(4)]
        self.assertEqual(choose(rows,[rest],.2)['width'],2)
        self.assertEqual(choose(rows,[rest,bend],.2)['width'],4)
