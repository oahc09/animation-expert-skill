import ast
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
            # Enforce the explicit allowlist without shipping the whole repository.
            for mod in (p/'tools').glob('*.py'):
                for node in ast.walk(ast.parse(mod.read_text())):
                    if isinstance(node,ast.ImportFrom):
                        prefix=node.module or ''
                        names=[prefix[6:]] if prefix.startswith('tools.') else (
                            [a.name for a in node.names] if prefix=='tools' else [])
                    elif isinstance(node,ast.Import):names=[a.name[6:] for a in node.names if a.name.startswith('tools.')]
                    else:continue
                    for name in names:self.assertTrue((p/'tools'/((name.replace('.','/'))+'.py')).is_file(),f'{mod.name} imports missing {name}')
            for cmd,args in [
                    ('fit-four-foot-rig',['--geometry','fixtures/mesh-rig/four-foot.json','--resolution','32','--out','feet.json']),
                    ('fit-four-foot-rig',['--geometry','fixtures/mesh-rig/four-foot.json','--method','sections','--out','sections.json']),
                    ('atlas-region',['fixtures/wardrobe/atlas/pages.json','--bank','outfit','--name','hood','--out','hood.png']),
                    ('apply-correctives',['fixtures/binding/ribbon-table.json','fixtures/binding/ribbon-pose.json','--out','corrected.json']),
                    ('bind-accessory',['fixtures/binding/open-sleeve.json','--out','garment.json']),
                    ('compare-deform',['--out','isolated-deform']),
                    ('sample-slots',['fixtures/wardrobe/dragonbones-display-lists.json','--animation','turn','--frame','4.5','--skin','winter','--out','slots.json']),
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
            self.assertEqual(set(json.loads((p/'feet.json').read_bytes())['supportLandmarks']['landmarks']),{'hindMinus','hindPlus','foreMinus','forePlus'})
            self.assertEqual(len(json.loads((p/'sections.json').read_bytes())['nodes']),14)
            from PIL import Image
            with Image.open(p/'hood.png') as im:self.assertEqual(im.size,(72,64));self.assertIsNotNone(im.getbbox())
            self.assertEqual(json.loads((p/'corrected.json').read_bytes())['status'],'APPLIED')
            self.assertEqual(json.loads((p/'garment.json').read_bytes())[0]['weights'],[.5,.5])
            self.assertEqual(json.loads((p/'dbdt.json').read_bytes())[0]['ir']['clips']['ear-nod']['frames'],12)
            self.assertEqual(json.loads((p/'slot.json').read_bytes())['conclusion'],'SK03/06')
            self.assertTrue(all(r['status']=='PASS' for r in json.loads((p/'import.json').read_bytes())))
            self.assertEqual(len(json.loads((p/'weights.json').read_bytes())['vertices']),148)
            self.assertEqual(len(json.loads((p/'isolated-deform/report.json').read_bytes())['rows']),18)
            self.assertEqual(len(json.loads((p/'slots.json').read_bytes())['setupOrder']),4)
