import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
from tools.rig_embedding import edit,embed,validate
from tools.rig_embedding_case import fixture

class EmbeddingTests(unittest.TestCase):
    def test_anatomical_tip_names_and_parents_are_preserved(self):
        for kind in ('biped','quadruped','tailed'):
            m,t,g=fixture(kind);r=embed(m,t);self.assertEqual(r['status'],'CANDIDATE')
            self.assertEqual({(n['id'],n['parent']) for n in r['nodes']},{(n['id'],n['parent']) for n in g})
    def test_reject_instead_of_silently_pruning(self):
        for k in ('detached','occluded','garment'):
            m,t,_=fixture(k);r=embed(m,t);self.assertEqual('REVIEW',r['status']);self.assertFalse(r['nodes'])
    def test_local_correction_atomic_locks(self):
        m,t,_=fixture('biped');tree=embed(m,t)['nodes'];tree[0]['locks']=['xy']
        a,dirty=edit(tree,{'pelvis':[61,72]})
        self.assertEqual(dirty,['leftFoot','pelvis','rightFoot']);self.assertNotEqual(tree,a)
        with self.assertRaises(ValueError):edit(tree,{'chest':[0,0]})
        with self.assertRaises(ValueError):edit(tree,{'pelvis':tree[0]['xy']})
        t[0]['parent']=t[1]['id']
        with self.assertRaises(ValueError):validate(t)
    def test_public_cli_review_exit_not_export_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);timer=[]
            for k,code in [('biped',0),('detached',3)]:
                m,t,_=fixture(k);Image.fromarray((m*255).astype('uint8')).save(p/'mask.png')
                (p/'template.json').write_text(json.dumps(t))
                cmd=[sys.executable,'animctl','fit-silhouette','--mask',str(p/'mask.png'),'--template',str(p/'template.json'),'--out',str(p/'result.json')]
                self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,code)
                r=json.loads((p/'result.json').read_text());self.assertIn('inputSHA256',r)
