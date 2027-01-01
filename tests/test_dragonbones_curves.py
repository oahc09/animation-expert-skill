"""Independent DragonBones Core reference: original source-format motion oracles, not our sampler."""
import base64,json,math,unittest
from pathlib import Path
from tools.dragonbones_asset import decode,sample_offset
from tools.rig_import import InputError
class Curves(unittest.TestCase):
    def test_motion_oracle_and_file_equivalence(self):
        evidence=json.loads(Path('reports/v1.0.1/host/dragonbones-source/motion.json').read_text())
        total=0;nominal_mismatches=[]
        for key in ('hold-linear','ease-cubic'):
            case=evidence[key]
            json_ir=decode(Path(case['fixture']).read_bytes(),[]);db_ir=decode(base64.b64decode(case['originalPackedBase64'],validate=True),[])
            self.assertEqual(json_ir,db_ir)
            for r in case['rows']:
                ir={'json':json_ir,'dbdt':db_ir}[r['type']];clip=ir['clips']['ear-nod'];t=r['at']
                x,y=sample_offset(clip,'ear',t)
                if max(abs(10-y-r['world'][4]),abs(23+x-r['world'][5]))>1e-8:
                    nominal_mismatches.append((key,r['type'],r['at'],r['order']))
                x,y=sample_offset(clip,'ear',r['sourceAt'])
                # Independently composed authored parent +90°, translation (10,20), child local X 3.
                observed=[0.,-1.,1.,0.,10-y,23+x]
                self.assertLess(max(abs(a-b) for a,b in zip(r['world'],observed)),1e-8);total+=1
        self.assertEqual(total,436)
        self.assertEqual(nominal_mismatches,[('hold-linear','json',8,'advance'),('hold-linear','dbdt',8,'advance')])
    def test_preserve_original_and_refuse_unsupported_controls(self):
        d=json.loads(Path('fixtures/import/dragonbones-ear-easing.json').read_text());keys=d['armature'][0]['animation'][0]['bone'][0]['translateFrame']
        for curve in ([.9,0,.1,1],[0,1],['.4',0,.6,1]):
            keys[3]['curve']=curve
            with self.assertRaisesRegex(InputError,'curve'):decode(json.dumps(d).encode(),[])
        keys[3].pop('curve');keys[3]['tweenEasing']=2.1
        with self.assertRaisesRegex(InputError,'tweenEasing'):decode(json.dumps(d).encode(),[])
