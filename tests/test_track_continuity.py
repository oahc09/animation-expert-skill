import unittest
import numpy as np
import cv2
from tools.track_identity import SceneIdentityTracks
from tools.track_continuity import ContinuousTracks
from tests.test_track_identity import scene


class ContinuousCases(unittest.TestCase):
    def test_contiguous_rotation_and_translation_keep_local_evidence(self):
        # Analytic center stays at the transformed center; no reference
        # coordinates are provided to either tracker after initialization.
        base=np.full((160,250,3),32,np.uint8)
        base[40:120,55:135]=np.random.default_rng(707).integers(32,210,(80,80,3),dtype='uint8')
        c=np.array([95.,80.])
        old=SceneIdentityTracks(base,[c.tolist()]);new=ContinuousTracks(base,[c.tolist()])
        counts=[0,0];errors=[]
        for i in range(1,41):
            M=cv2.getRotationMatrix2D(tuple(c),i*1.3,1.)
            M[:,2]+=[i,0]
            rgb=cv2.warpAffine(base,M,(250,160),borderValue=(32,32,32))
            for j,tracker in enumerate((old,new)):
                row=tracker.update(rgb)[0]
                if row['xy'] is not None:
                    counts[j]+=1
                    if j:errors.append(np.linalg.norm(np.array(row['xy'])-(c+[i,0])))
        self.assertLess(counts[0],40)
        self.assertEqual(counts[1],40)
        self.assertLess(max(errors),1.)

    def test_old_identity_ambiguity_and_unique_gap_unchanged(self):
        a,b,blank=scene()
        unique=ContinuousTracks(a,[[45,45]])
        self.assertIsNone(unique.update(blank)[0]['xy'])
        self.assertIsNotNone(unique.update(a)[0]['xy'])
        duplicate=ContinuousTracks(b,[[45,45]])
        self.assertIsNone(duplicate.update(blank)[0]['xy'])
        self.assertIsNone(duplicate.update(b)[0]['xy'])
        self.assertIsNone(duplicate.update(a)[0]['xy'])

    def test_isoluminant_replacement_and_uniform_initial_still_rejected(self):
        from tools.visible_tracks import gray
        y=np.random.default_rng(1706).integers(30,71,(25,25),dtype=np.uint8)
        a=np.full((82,94,3),48,np.uint8);b=a.copy()
        for im,k,idx in [(a,.299,0),(b,.587,1)]:
            im[26:51,34:59]=0;im[26:51,34:59,idx]=np.rint(y/k).astype('uint8')
        np.testing.assert_array_equal(gray(a),gray(b))
        tr=ContinuousTracks(a,[[46,38]])
        self.assertIsNone(tr.update(b)[0]['xy'])
        self.assertIsNone(tr.update(b)[0]['xy'])
        with self.assertRaises(ValueError):
            ContinuousTracks(np.zeros_like(a),[[46,38]])

    def test_independent_queries_not_reference_to_each_other(self):
        a,b,_=scene()
        one=ContinuousTracks(b,[[45,45]])
        two=ContinuousTracks(b,[[45,45],[185,45]])
        self.assertEqual(one.update(b)[0],two.update(b)[0])

    def test_real_png_manifest_entry_keeps_unknown_during_gap(self):
        import json
        import tempfile
        from pathlib import Path
        from PIL import Image
        from tools.track_identity import run
        with tempfile.TemporaryDirectory() as work:
            p=Path(work)
            a,b,blank=scene()
            for k,im in enumerate((b,blank,b)):
                Image.fromarray(im).save(p/(str(k)+'.png'))
            m=dict(first=[[45,45]],frames=[dict(timeUs=k*33000,file=str(k)+'.png') for k in range(3)])
            f=p/'manifest.json'; f.write_text(json.dumps(m))
            dest=p/'result.json';run(f,dest,observer_type=ContinuousTracks)
            rows=json.loads(dest.read_bytes())['frames']
            self.assertEqual([v['points'][0]['xy'] for v in rows],[[45.,45.],None,None])
