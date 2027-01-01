import json,os,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
from tools.package_skill import build

class PortableAnimWorkflow(unittest.TestCase):
    def test_archive_only_entrypoints_no_source_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);build(root/'build')
            with zipfile.ZipFile(root/'build/animation-expert-skill.zip') as z:z.extractall(root/'isolated')
            w=root/'isolated/animation-expert-skill';env=dict(os.environ);env.pop('PYTHONPATH',None)
            def run(*args):subprocess.run([sys.executable,'-m',*args],cwd=w,env=env,check=True,capture_output=True)
            run('tools.advisor','fit-four-foot-rig','--method','sections','--geometry','fixtures/mesh-rig/four-foot.json','--out','start.json')
            run('tools.calibrated_sections','apply','start.json','fixtures/rig/quaternius-deer-corrections.json','--family','Quaternius Ultimate Animals','--out','rig.json')
            run('tools.rig_control_layout','rig.json','fixtures/rig/quaternius-family-control-layout.json','--family','Quaternius Ultimate Animals','--out','end.gltf')
            g=json.loads((w/'end.gltf').read_bytes());self.assertEqual(sum(n['extras']['role']=='control' for n in g['nodes']),4)
            tile=np.random.default_rng(20).integers(0,255,(32,32,3),dtype=np.uint8);times=[0,30221,70260]
            for i,t in enumerate(times):Image.fromarray(np.roll(tile,i,axis=1)).save(w/f'f{i}.png')
            (w/'input.json').write_text(json.dumps({'first':[[14,14]],'last':[[16,14]],'frames':[{'file':f'f{i}.png','timeUs':t} for i,t in enumerate(times)]}))
            run('tools.endpoint_video_tracks','input.json','--out','edited.json');d=json.loads((w/'edited.json').read_bytes());self.assertEqual([r['timeUs'] for r in d['frames']],times);self.assertLess(abs(d['frames'][1]['points'][0]['xy'][0]-15),.5)
