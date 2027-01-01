import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from tools.package_skill import build
from tools.slot_diagnosis import diagnose

class PortableRigTests(unittest.TestCase):
    def test_evidence_not_symptom(self):
        d=json.loads(Path('fixtures/diagnosis/scarf-owner.json').read_bytes())
        self.assertEqual(diagnose(d)['conclusion'],'SK03/06')
        d['ablations']={};self.assertEqual(diagnose(d)['conclusion'],'insufficient-or-competing-evidence')
        last=d['samples'][-1];last['cacheEpoch']-=1
        d['ablations']={'noCache':True,'noFFD':False}
        r=diagnose(d);self.assertEqual(r['conclusion'],'SK14');self.assertEqual(r['firstUs'],'16000')
        self.assertEqual(r['candidates'][0]['evidence'],'contradicted-by-replay')
        del last['world']
        with self.assertRaises(ValueError):diagnose(d)

    def test_isolated_zip_real_commands(self):
        with tempfile.TemporaryDirectory() as base:
            base=Path(base);build(base/'built')
            archive=base/'built/animation-expert-skill.zip'
            with zipfile.ZipFile(archive) as z:
                self.assertIsNone(z.testzip());z.extractall(base/'elsewhere')
            p=base/'elsewhere/animation-expert-skill'
            for cmd,args in [
                    ('import-check',['--report','import.json']),
                    ('import-check',['--profiles','dragonbones','--input','fixtures/import/dragonbones-ear.dbbin','--report','dbdt.json']),
                    ('vector-ops',['fixtures/vector-ops/difference.json','--out','difference.json']),
                    ('fit-mesh-rig',['--geometry','fixtures/mesh-rig/box.json','--template','fixtures/mesh-rig/tree.json','--resolution','16','--out','rig.json']),
                    ('inspect-slot',['fixtures/diagnosis/scarf-owner.json','--out','slot.json']),
                    ('solve-weights',['--methods','graph,heat,bbw','--out','weights.json'])]:
                # The subprocess resolves its package solely from the extracted release, not the checkout.
                import os
                env=dict(os.environ);env.pop('PYTHONPATH',None)
                subprocess.run([sys.executable,'-m','tools.advisor',cmd,*args],cwd=p,env=env,check=True)
            self.assertEqual(json.loads((p/'dbdt.json').read_bytes())[0]['ir']['clips']['ear-nod']['frames'],12)
            self.assertEqual(json.loads((p/'slot.json').read_bytes())['conclusion'],'SK03/06')
            self.assertTrue(all(r['status']=='PASS' for r in json.loads((p/'import.json').read_bytes())))
            self.assertEqual(len(json.loads((p/'weights.json').read_bytes())['vertices']),148)
