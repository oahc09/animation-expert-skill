"""User-facing tests: normal tracking, opaque frames, ambiguous identity, and untouched source times."""
import json, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from tools.endpoint_video_tracks import link,run

class LockedTracks(unittest.TestCase):
    def setUp(self):
        self.pattern=np.random.default_rng(13).integers(0,255,(17,17,3),dtype=np.uint8)
    def frame(self,t,hidden=False):
        a=np.full((72,120,3),22,'uint8')
        if not hidden:
            for x in [22+t,72+t]:a[22:39,x:x+17]=self.pattern
        return a
    def test_pinned_surfaces_reject_missing_frames(self):
        frames=[self.frame(t,4<=t<=8) for t in range(13)]
        for profile in ('flow','consensus'):
            rows=link(frames,[[30,30],None],[[42,30],None],profile)
            self.assertEqual(rows[0][0]['xy'],[30.,30.]);self.assertEqual(rows[-1][0]['xy'],[42.,30.])
            for t in range(4,9):self.assertIsNone(rows[t][0]['xy'])
            self.assertLess(abs(rows[10][0]['xy'][0]-40),.3)
            self.assertTrue(all(row[1]['xy'] is None for row in rows))
    def test_ambiguous_identity_does_not_interpolate(self):
        frames=[self.frame(t) for t in range(5)]
        rows=link(frames,[[30,30]],[[84,30]])
        self.assertEqual(rows[2][0],{'xy':None,'source':'disagreement'})
    def test_input_outside_viewport_rejected(self):
        frames=[self.frame(0),self.frame(1)]
        for bad in [[120,3],[-1,0],[float('nan'),1],[2],[1,float('inf')]]:
            with self.subTest(pin=bad),self.assertRaises(ValueError):link(frames,[[30,30]],[bad])
    def test_manifest_exact_time_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);ticks=[0,17001,52044,100001]
            for t in range(4):Image.fromarray(self.frame(t)).save(p/f'{t}.png')
            m={'frames':[{'file':f'{t}.png','timeUs':us} for t,us in enumerate(ticks)],'first':[[30,30]],'last':[[33,30]]}
            src=p/'input.json';dst=p/'out.json';src.write_text(json.dumps(m));run(src,dst)
            q=json.loads(dst.read_bytes());self.assertEqual([r['timeUs'] for r in q['frames']],ticks)
            self.assertLess(abs(q['frames'][1]['points'][0]['xy'][0]-31),.3)
            with self.assertRaises(FileExistsError):run(src,dst)
            m['frames'][2]['timeUs']=0;src.write_text(json.dumps(m))
            with self.assertRaises(ValueError):run(src,p/'bad.json')
