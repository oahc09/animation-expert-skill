import unittest,numpy as np
from tools.visible_tracks import VisibleTracks
from tools.track_identity import SceneIdentityTracks
def scene():
 a=np.full((96,240,3),25,np.uint8);tile=np.random.default_rng(31).integers(27,226,(21,21,3),dtype='uint8');a[35:56,35:56]=tile
 b=a.copy();b[35:56,175:196]=tile;return a,b,np.full_like(a,25)
class Identity(unittest.TestCase):
 def test_far_duplicate_yields_same_frame_for_two_incompatible_world_histories(self):
  a,b,blank=scene();old=VisibleTracks(b,[[45,45]]);new=SceneIdentityTracks(b,[[45,45]])
  for obs in (old,new):self.assertIsNone(obs.update(blank)[0]['xy'])
  self.assertIsNotNone(old.update(b)[0]['xy']);self.assertIsNone(new.update(b)[0]['xy']);self.assertIsNone(new.update(a)[0]['xy'])
 def test_unique_after_gap_is_still_observed_and_no_gap_is_unchanged(self):
  a,b,blank=scene();new=SceneIdentityTracks(a,[[45,45]]);self.assertIsNone(new.update(blank)[0]['xy']);self.assertIsNotNone(new.update(a)[0]['xy'])
  new=SceneIdentityTracks(b,[[45,45]]);old=VisibleTracks(b,[[45,45]]);self.assertEqual(new.update(b),old.update(b))
 def test_new_remote_double_after_the_gap_is_also_an_ambiguous_assignment(self):
  a,b,blank=scene();new=SceneIdentityTracks(a,[[45,45]]);new.update(blank);self.assertIsNone(new.update(b)[0]['xy'])
 def test_real_png_entry_rejects_out_of_order_time_and_does_not_hold_hidden_value(self):
  import json,tempfile
  from pathlib import Path
  from PIL import Image
  from tools.track_identity import run
  with tempfile.TemporaryDirectory() as wd:
   p=Path(wd);a,b,blank=scene()
   for i,im in enumerate([b,blank,b]):Image.fromarray(im).save(p/(str(i)+'.png'))
   m={'first':[[45,45]],'frames':[{'timeUs':i*33000,'file':str(i)+'.png'} for i in range(3)]};f=p/'manifest';f.write_text(json.dumps(m));out=p/'result';run(f,out);r=json.loads(out.read_bytes())
   self.assertEqual([v['points'][0]['xy'] for v in r['frames']],[[45.,45.],None,None])
   m['frames'][2]['timeUs']=1;f.write_text(json.dumps(m))
   with self.assertRaisesRegex(ValueError,'increasing'):run(f,p/'bad')
