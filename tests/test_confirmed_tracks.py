import unittest
import cv2,numpy as np
from tools.confirmed_tracks import ConfirmedTracks

class ConfirmedTrackTests(unittest.TestCase):
    def test_fixed_pixel_translation_and_true_reappearance(self):
        rng=np.random.default_rng(99)
        im=rng.integers(28,228,size=(96,116,3),dtype=np.uint8);seeds=np.array([[47,36],[65,61]],dtype=np.float32)
        tr=ConfirmedTracks(im,seeds)
        def shift(dx):
            return cv2.warpAffine(im,np.array([[1,0,dx],[0,1,0.]],float),(116,96))
        for d in [1,2]:
            r=tr.update(shift(d))
            for i,p in enumerate(r):
                self.assertEqual(p['source'],'observed');np.testing.assert_allclose(p['xy'],seeds[i]+[d,0],atol=.55)
        for _ in range(3):
            for p in tr.update(np.full_like(im,35)):self.assertIsNone(p['xy']);self.assertEqual(p['confidence'],0)
        for i,p in enumerate(tr.update(shift(3))):
            self.assertEqual(p['source'],'reacquired');np.testing.assert_allclose(p['xy'],seeds[i]+[3,0],atol=.55)
    def test_disagreement_does_not_average_coordinates(self):
        class Input:
            def __init__(self,x):self.x=iter(x)
            def update(self,_):
                xy=next(self.x);return [dict(xy=xy,source='observed',confidence=.8)]
        tr=ConfirmedTracks.__new__(ConfirmedTracks);tr.live=np.array([True])
        tr.a=Input([[10,4],[10,4],[10,4],None]);tr.b=Input([[6,4],[8,4],[9,4],[10,4]])
        self.assertIsNone(tr.update(None)[0]['xy']);self.assertEqual(tr.update(None)[0]['source'],'reacquired')
        self.assertEqual(tr.update(None)[0]['source'],'observed');self.assertIsNone(tr.update(None)[0]['xy'])
    def test_no_predictions_is_unknown_not_zero_error(self):
        from tools.visible_tracks_case import error_summary
        self.assertEqual(error_summary([]),(None,None));self.assertEqual(error_summary([0.]),(0.,0.))
