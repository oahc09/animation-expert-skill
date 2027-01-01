import copy,json,tempfile,unittest
from pathlib import Path
import numpy as np
from tools.freeze_quad_prediction import freeze
from tools.quad_sections import predict
from tools.host_evidence_v101 import shared_handoff
from tests.test_quadruped_support import box,fixture

class SectionAndGestureTests(unittest.TestCase):
    def test_supported_trunk_invariant_and_rejects_missing_foot(self):
        pieces=fixture();tri=np.concatenate(pieces);a=predict(tri)
        self.assertEqual(a['decision'],'CANDIDATE')
        shift=np.array([17.,-3.,45.]);b=predict(tri[::-1,::-1]*1.5+shift)
        self.assertEqual({n['id'] for n in a['nodes']},{n['id'] for n in b['nodes']})
        pos={n['id']:n['world'] for n in b['nodes']}
        for n in a['nodes']:np.testing.assert_allclose(pos[n['id']],np.asarray(n['world'])*1.5+shift,atol=1e-6)
        for v in (pieces[1:],pieces+[box([-3,-.3,-5],[3,.9,5])]):
            result=predict(np.concatenate(v));self.assertEqual((result['decision'],result['nodes']),('REVIEW',[]))

    def test_freeze_refuses_to_overwrite_and_reads_no_bone_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/'input.json';out=p/'predicted.json';src.write_text(json.dumps(np.concatenate(fixture()).tolist()))
            freeze(src,out);before=out.read_bytes();freeze(src,out);self.assertEqual(out.read_bytes(),before)
            src.write_text(json.dumps(np.concatenate(fixture()[1:]).tolist()))
            with self.assertRaisesRegex(ValueError,'different frozen'):freeze(src,out)
            self.assertEqual(out.read_bytes(),before)

    def test_genuine_g_record_and_not_a_rig_or_self_signed_device(self):
        src=Path('reports/v1.0.1/host/shared-gesture/report.json');actual=json.loads(src.read_bytes());self.assertTrue(shared_handoff(actual))
        for mod in ('identity','late','jump','pixels','early-terminal','repeated-terminal','raf'):
            r=copy.deepcopy(actual)
            if mod=='identity':r['live']['identity']=False
            elif mod=='late':r['cuts'][0]['stale']=True
            elif mod=='jump':r['cuts'][2]['velocityJump']=.01
            elif mod=='pixels':r['sameOwnerPixels']=1
            elif mod=='early-terminal':r['live']['events'].insert(4,['terminal','complete'])
            elif mod=='repeated-terminal':r['cuts'][1]['twice']='complete'
            else:r['live']['ticks']=[1,2,2,3,4,5]
            self.assertFalse(shared_handoff(r),mod)
        gates={g['id']:g for g in json.loads(Path('release-manifest.v1.0.1.json').read_bytes())['gates']}
        self.assertEqual(gates['G']['record'],src.as_posix());self.assertNotEqual(gates['G']['verdict'],'READY_FOR_REVIEW')
        self.assertFalse(any('quad-rig' in p for p in gates['G']['additionalEvidence']))
