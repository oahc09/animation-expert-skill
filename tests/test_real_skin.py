import json,unittest
from pathlib import Path
import numpy as np
from tools.robot_raster import decode_weights
from tools.volume_skin import fit_volume

class RealSkin(unittest.TestCase):
    def test_affine_translation_control(self):
        raw=np.array([[.6,.9,0,0],[.4,.6,0,0]])
        weights,info=decode_weights(raw);self.assertEqual(info['correctedRows'],1)
        # Algebraically independent oracle: both joints transform a point by +3 and +8.
        x=np.array([5,10,0,0])  # source point 2 + joint translations
        self.assertAlmostEqual(float(raw[0]@x),12)
        np.testing.assert_allclose(weights@x,[8,8]);np.testing.assert_allclose(raw[0],[.6,.9,0,0])
        for bad in [[0,0,0,0],[-1,2,0,0],[np.nan,1,0,0]]:
            with self.assertRaises(ValueError):decode_weights([bad])
    def test_volume_and_missing_handles(self):
        xyz=np.array(json.loads(Path('fixtures/mesh-rig/box.json').read_text()))
        V,idx=np.unique(xyz.reshape(-1,3),axis=0,return_inverse=True);F=idx.reshape(-1,3)
        segs=np.array([[[0,0,0],[0,0,1]],[[1,1,0],[1,1,1]]])
        ws,d=fit_volume(V,F,segs,14)
        self.assertGreater(d['sealed'],0)
        for w in ws.values():np.testing.assert_allclose(w.sum(1),1);self.assertTrue((w>=0).all());self.assertGreater(w[0,0],w[-1,0])
        with self.assertRaisesRegex(ValueError,'distinguishable'):fit_volume(V,F,np.repeat(segs[:1],2,axis=0),14)
