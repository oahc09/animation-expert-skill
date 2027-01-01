import json,copy,unittest
from pathlib import Path
from tools.candidate_overview import render
from tools.host_evidence_v101 import CONTROLS
class LiveGates(unittest.TestCase):
 def test_table_matches_manifest_and_links(self):
  doc=json.loads(Path('release-manifest.v1.0.1.json').read_text());text=render(doc)
  self.assertEqual(Path('docs/v1.0.1-live-gates-2027-01-01.md').read_text(),text)
  for g in doc['gates']:
   self.assertEqual(text.count('| '+g['id']+' |'),1)
   for x in g.get('additionalEvidence',[]):self.assertIn(x,doc['artifacts'])
 def test_local_controls_reject_broken_fixtures(self):
  bad={'dragonbones-source/compare.json':lambda v:v['rows'][0]['error'].update(root=.03),
       'dragonbones-source/motion.json':lambda v:v['ease-cubic']['rows'][0]['world'].__setitem__(4,100),
       'rig-workbench/report.json':lambda v:v['roundTrip'].update(reimportPixelDifferences=1),
       'articulated-contact/report.json':lambda v:v['rows'][0].update(maxContactPenetrationMetres=.15),
       'camera-runtime/report.json':lambda v:v['takes']['Obstacles']['metadata'].update(actorBounds=[0,-.01,1,1]),
       'shared-gesture/report.json':lambda v:v.update(sameOwnerPixels=1)}
  self.assertEqual(set(bad),set(CONTROLS))
  for p,fn in CONTROLS.items():
   change=bad[p]
   doc=json.loads((Path('reports/v1.0.1/host')/p).read_text());self.assertTrue(fn(doc));change(doc);self.assertFalse(fn(doc),p)
