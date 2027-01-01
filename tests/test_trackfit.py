import json
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np
from tools.trackfit import reconstruct


class TrackTest(unittest.TestCase):
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            track={'rights':'original fixture','holdoutUs':'400000','frames':[]}
            image=np.random.default_rng(17).integers(0,256,(256,256,3),dtype=np.uint8)
            for i in range(18):
                path=base/f'{i}.png'
                matrix=cv2.getRotationMatrix2D((128,128),i*.2,1+i*.001)
                frame=cv2.warpAffine(image,matrix,(256,256))
                cv2.imwrite(str(path),frame)
                track['frames'].append(dict(atUs=str(i*33333),image=path.name))
            manifest=base/'subject.json'
            manifest.write_text(json.dumps(track))
            self.assertEqual(reconstruct(manifest,base/'out'),0)
            fit=json.loads((base/'out/fit.json').read_text())
            self.assertAlmostEqual(fit['trace'][-1]['scale'],1.017,delta=.01)
            self.assertAlmostEqual(fit['trace'][-1]['angleRad'],np.deg2rad(-3.4),delta=.01)
