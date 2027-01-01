import unittest
import numpy as np
from tools.temporal_patch_bank import PatchBank
from tools.visible_tracks_case import observation_frames
class TemporalPatchBankTests(unittest.TestCase):
    def test_short_sources_keep_only_real_frames(self):
        self.assertEqual(observation_frames(29),list(range(2,29)));self.assertEqual(observation_frames(410),list(range(2,34)))
        with self.assertRaises(ValueError):observation_frames(18)
    def test_full_occlusion_is_not_motion_input(self):
        rng=np.random.default_rng(162)
        room=rng.integers(0,256,(80,90,3),dtype=np.uint8);off=np.zeros_like(room)
        v=PatchBank(room,[[30,19],[58,55]])
        for _ in range(8):v.update(room)
        for _ in range(3):
            rr=v.update(off);self.assertTrue(all(r['xy'] is None and r['source']=='unknown' for r in rr))
        q=v.update(room);self.assertTrue(all(r['xy'] is not None for r in q))
