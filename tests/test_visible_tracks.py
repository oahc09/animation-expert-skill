import unittest
import numpy as np
from tools.visible_tracks import VisibleTracks,fit_visible_layer
class VisibleTracksCases(unittest.TestCase):
    def test_uniform_and_full_mask(self):
        g=np.zeros((90,90,3),'uint8');anchor=[[32,32],[60,60]]
        with self.assertRaises(ValueError):VisibleTracks(g,anchor)
        textured=np.random.default_rng(0).integers(0,255,g.shape,dtype='uint8');m=VisibleTracks(textured,anchor)
        self.assertTrue(all(v['xy'] is None for v in m.update(g)))
    def test_mesh_does_not_emit_hidden_points(self):
        rest=np.array([[0,0],[5,0],[0,5],[5,5],[2,2]],float)
        rows=[dict(cameraStabilized=(v+[4,8]).tolist(),confidence=1) for v in rest];rows[2]={'xy':None}
        r=fit_visible_layer(rest,rows);self.assertEqual(r['status'],'OBSERVED');self.assertIsNone(r['keys'][2])
        for i in [0,1,3,4]:np.testing.assert_allclose(r['keys'][i],rest[i]+[4,8],atol=1e-8)
        self.assertEqual(fit_visible_layer(rest,[{'xy':None}]*5)['status'],'UNKNOWN')
