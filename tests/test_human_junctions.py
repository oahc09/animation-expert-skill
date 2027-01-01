import json,subprocess,sys,tempfile,unittest
from pathlib import Path
import numpy as np
from tools.human_junctions import predict
from tests.test_quadruped_support import box
class HumanSectionTests(unittest.TestCase):
    def test_ambiguous_box_declines_and_roundtrips_json_at_the_real_entry(self):
        t=box([-1,0,-.4],[1,4,.4]);r=predict(t);self.assertEqual(r['decision'],'REVIEW');self.assertEqual(r['nodes'],[])
        with tempfile.TemporaryDirectory() as wd:
            p=Path(wd);(p/'surface.json').write_text(json.dumps(t.tolist()))
            got=subprocess.run([sys.executable,'animctl','fit-human-rig','--geometry',str(p/'surface.json'),'--out',str(p/'result.json')],capture_output=True)
            self.assertEqual(got.returncode,3);self.assertEqual(json.loads((p/'result.json').read_bytes()),r)
    def test_invalid_mesh_is_not_a_refusal(self):
        with self.assertRaisesRegex(ValueError,'finite triangle'):predict(np.array([[[0.,0.,0.]]*3])*np.nan)

    def test_horizontal_pose_abstains_at_public_entry(self):
        with tempfile.TemporaryDirectory() as wd:
            p=Path(wd);mesh=box([-1,0,-.4],[1,4,.4]);(p/'mesh.json').write_text(json.dumps(mesh.tolist()))
            proc=subprocess.run([sys.executable,'animctl','fit-human-rig','--pose','t','--geometry',str(p/'mesh.json'),'--out',str(p/'r.json')],capture_output=True)
            self.assertEqual(proc.returncode,3);record=json.loads((p/'r.json').read_text());self.assertEqual(record['decision'],'REVIEW');self.assertFalse(record['nodes']);self.assertIn('arms',record['reason'])
