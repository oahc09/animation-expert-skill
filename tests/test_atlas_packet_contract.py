"""The static browser lab must consume the actual current native packets, not a stale export."""
import json,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class TestAtlasPackets(unittest.TestCase):
 def test_actual_binary_matches_every_shipped_orientation(self):
  plates=json.loads((ROOT/'fixtures/rig/atlas-packet-plates.json').read_text())
  for mir in ['normal','mirror']:
   for orientation in ['upright','cw']:
    actual=json.loads(subprocess.check_output([str(ROOT/'out/cpu/atlas_packet_scene'),mir,orientation]))
    self.assertEqual(actual,plates[mir+'-'+orientation]);self.assertEqual([r['slots'] for r in actual['packets']],[['base'],['veil'],['rim'],['badge']])
 def test_rotating_page_only_readdresses_texels_not_mesh(self):
  p=json.loads((ROOT/'fixtures/rig/atlas-packet-plates.json').read_text())
  for mirror in ['normal','mirror']:
   for a,b in zip(p[mirror+'-upright']['packets'],p[mirror+'-cw']['packets']):
    self.assertEqual([v[:2]+v[4:] for v in a['data']],[v[:2]+v[4:] for v in b['data']])
    for u,v in zip(a['data'],b['data']):
     self.assertAlmostEqual(v[2]*16,3+4-(u[3]*16-4));self.assertAlmostEqual(v[3]*16,4+(u[2]*16-3))
