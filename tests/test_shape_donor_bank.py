import copy,json,unittest
from pathlib import Path
import numpy as np
from tools.shape_donor_bank import choose,record,shape
from tools.compound_hoof import predict
from tests.test_quadruped_support import fixture
class ShapeBankTests(unittest.TestCase):
    def test_renamed_recolored_or_transformed_same_geometry_is_not_a_distinct_donor(self):
        a=np.concatenate(fixture());r=predict(a);q={v['id']:v['world'] for v in r['nodes']};d=record(a,r,q,'studio','one')
        b=a[::-1,::-1]*1.9+[4.,-8.,7.];s=predict(b);self.assertEqual(shape(b,s)['meshKey'],d['meshKey']);self.assertEqual(choose(b,s,[d],'studio')['decision'],'REVIEW')
        with self.assertRaisesRegex(ValueError,'duplicate'):choose(a,r,[d,{**d,'label':'recolor'}],'studio')
    def test_refuse_other_family_and_negative_limits(self):
        a=np.concatenate(fixture());r=predict(a);q={v['id']:v['world'] for v in r['nodes']};d=record(a,r,q,'studio','one')
        with self.assertRaisesRegex(ValueError,'family'):choose(a,r,[d],'other')
        with self.assertRaisesRegex(ValueError,'distance'):choose(a,r,[d],'studio',limit=0)
        b=a.copy();b[:,:,2]*=1.25;s=predict(b);self.assertEqual(choose(b,s,[d],'studio',limit=.0001)['decision'],'REVIEW')
        self.assertEqual(choose(b,s,[d],'studio')['donorRanking'][0]['label'],'one')
    def test_side_with_no_contact_is_never_created_by_matching(self):
        t=np.concatenate(fixture()[1:]);r=predict(t);self.assertEqual(choose(t,r,[{}],'studio')['decision'],'REVIEW')
    def test_cli_corrections_only_move_the_locked_world_point(self):
        import subprocess,sys,tempfile
        t=np.concatenate(fixture());r=predict(t);q={n['id']:n['world'] for n in r['nodes']};d=record(t,r,q,'studio','d');u=t.copy();u[:,:,2]*=1.25;s=predict(u)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp);files={'mesh':u.tolist(),'rig':s,'donors':[d],'pins':{'pelvis':(np.asarray(q['pelvis'])+[.1,.3,.5]).tolist()}}
            for k,v in files.items():(f/k).write_text(json.dumps(v))
            subprocess.run([sys.executable,'-m','tools.shape_donor_bank','propose',str(f/'mesh'),str(f/'rig'),str(f/'donors'),'--family','studio','--pins',str(f/'pins'),'--out',str(f/'result')],check=True)
            actual=json.loads((f/'result').read_bytes());old=choose(u,s,[d],'studio')
            for a,b in zip(actual['nodes'],old['nodes']):
                self.assertEqual(a['world'],files['pins']['pelvis'] if a['id']=='pelvis' else b['world']);self.assertEqual(a['locked'],a['id']=='pelvis')
