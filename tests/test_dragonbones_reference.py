import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
import numpy as np
from tools.dragonbones_pose_case import cases
from tools.rig_import import setup,InputError
class DragonBonesReference(unittest.TestCase):
    def test_272_reference_poses(self):
        data=np.load('reports/v1.0.1/host/dragonbones-source/golden.npz',allow_pickle=False);cs=cases()
        self.assertEqual(len(cs),272)
        for i,c in enumerate(cs):
            self.assertEqual(c['id'],str(data['ids'][i]));ir=setup(c['document'],'dragonbones',[])
            for j in np.flatnonzero(data['used'][i]):np.testing.assert_allclose(ir['world'][str(data['names'][i,j])],data['matrix'][i,j],rtol=0,atol=1e-8)
    def test_import_entry_keeps_source_and_invalid_flags_do_not_silently_pass(self):
        c=cases()[64];d=c['document']
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'armature.json';out=Path(tmp)/'result.json';f.write_text(json.dumps(d));before=f.read_bytes()
            subprocess.run([sys.executable,'animctl','import-check','--profiles','dragonbones','--input',str(f),'--report',str(out)],check=True,capture_output=True)
            row=json.loads(out.read_text())[0];self.assertEqual(row['status'],'PASS')
            self.assertEqual(row['ir']['scope'],'setup-pose/source-inheritance-4flags');self.assertEqual(before,f.read_bytes())
        d['armature'][0]['bone'][0]['inheritRotation']='false'
        with self.assertRaisesRegex(InputError,'boolean'):setup(d,'dragonbones',[])
