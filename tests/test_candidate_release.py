import copy,hashlib,json,shutil,tempfile,unittest
from pathlib import Path
from tools.candidate_release import check,device_evidence,blind_evidence

class CandidateReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.name='release-manifest.v1.0.1.json';self.doc=json.loads(Path(self.name).read_bytes())
        for path in self.doc['artifacts']:
            src=Path(path);dst=self.root/path;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
    def run_check(self):
        p=self.root/self.name;p.write_text(json.dumps(self.doc));return check(p)
    def test_unsigned_manifest_is_blocked_not_pass(self):
        rc,r=self.run_check();self.assertEqual(rc,3);self.assertEqual(len(r['unsignedOrPartial']),49);self.assertEqual(r['external']['device'],'MISSING')
    def test_tampered_owner_fails_even_with_updated_digest(self):
        rel='fixtures/diagnosis/scarf-owner.json';p=self.root/rel;x=json.loads(p.read_bytes());x['samples'][1]['owner']='scarf3';p.write_text(json.dumps(x))
        self.doc['artifacts'][rel]=hashlib.sha256(p.read_bytes()).hexdigest()
        rc,r=self.run_check();self.assertEqual(rc,1);self.assertIn('semantic control failed '+rel,r['faults'])
    def test_fake_cache_hit_fails_even_with_updated_digest(self):
        rel='reports/v1.0.1/host/instances/report.json';p=self.root/rel;x=json.loads(p.read_bytes());r=x['records'][0];r['hits']+=1;r['misses']-=1;p.write_text(json.dumps(x))
        self.doc['artifacts'][rel]=hashlib.sha256(p.read_bytes()).hexdigest()
        rc,r=self.run_check();self.assertEqual(rc,1);self.assertIn('semantic control failed '+rel,r['faults'])
    def test_missing_device_and_duplicate_study_fail(self):
        self.assertEqual(device_evidence([{'serialForStudy':'one'}]),'INVALID_MISSING_SECOND_DEVICE')
        self.assertEqual(device_evidence([{'serialForStudy':'same'}]*2),'INVALID_DUPLICATED_DEVICE')
        self.assertEqual(blind_evidence([{'unit':'T02','type':'algorithm'}]*111),'INVALID_COVERAGE')
    def test_ready_for_review_is_not_a_release_and_checks_real_budget(self):
        rc,r=self.run_check();self.assertEqual(rc,3);self.assertIn('T04',r['readyForReview']);self.assertNotIn('T04',r['engineeringPartial'])
        self.assertIn('T04',r['unsignedOrPartial'])
        rel='reports/v1.0.1/host/compression/Walking-budget.json';p=self.root/rel;x=json.loads(p.read_bytes());x['maxWorldSceneUnits']=.002;p.write_text(json.dumps(x))
        self.doc['artifacts'][rel]=hashlib.sha256(p.read_bytes()).hexdigest();self.assertEqual(self.run_check()[0],1)
    def test_missing_clause_and_changed_file(self):
        rel=next(iter(self.doc['artifacts']));(self.root/rel).write_text('changed');self.assertEqual(self.run_check()[0],1)
        self.doc['gates'].pop()
        with self.assertRaisesRegex(ValueError,'tracked'):self.run_check()
