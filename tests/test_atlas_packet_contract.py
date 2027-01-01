"""The static browser lab must consume the actual current native packets, not a stale export."""
import json,struct,subprocess,unittest
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
from tools.gpu_packet_contract import upload_contract

class TestAtlasPackets(unittest.TestCase):
 def test_actual_binary_matches_every_shipped_orientation(self):
  plates=json.loads((ROOT/'fixtures/rig/atlas-packet-plates.json').read_text())
  for mir in ['normal','mirror']:
   for orientation in ['upright','cw']:
    actual=json.loads(subprocess.check_output([str(ROOT/'out/cpu/atlas_packet_scene'),mir,orientation]))
    self.assertEqual(upload_contract(actual),upload_contract(plates[mir+'-'+orientation]));self.assertEqual([r['slots'] for r in actual['packets']],[['base'],['veil'],['rim'],['badge']])
 def test_one_gpu_ulp_and_packet_reorder_remain_visible(self):
  plate=json.loads((ROOT/'fixtures/rig/atlas-packet-plates.json').read_text())['normal-upright']
  c=deepcopy(plate);v=c['packets'][0]['data'][0];old=v[4];bits=struct.unpack('<I',struct.pack('<f',old))[0]
  v[4]=struct.unpack('<f',struct.pack('<I',bits+1))[0]
  self.assertNotEqual(upload_contract(plate),upload_contract(c))
  c=deepcopy(plate);c['packets'][0],c['packets'][2]=c['packets'][2],c['packets'][0]
  self.assertNotEqual(upload_contract(plate),upload_contract(c))
  c=deepcopy(plate);c['packets'][0]['data'][0].pop()
  with self.assertRaises(ValueError):upload_contract(c)
 def test_rotating_page_only_readdresses_texels_not_mesh(self):
  p=json.loads((ROOT/'fixtures/rig/atlas-packet-plates.json').read_text())
  for mirror in ['normal','mirror']:
   for a,b in zip(p[mirror+'-upright']['packets'],p[mirror+'-cw']['packets']):
    self.assertEqual([v[:2]+v[4:] for v in a['data']],[v[:2]+v[4:] for v in b['data']])
    for u,v in zip(a['data'],b['data']):
     self.assertAlmostEqual(v[2]*16,3+4-(u[3]*16-4));self.assertAlmostEqual(v[3]*16,4+(u[2]*16-3))
