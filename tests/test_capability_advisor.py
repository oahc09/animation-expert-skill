import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from tools.capability_advisor import EXPECTED, DIR, metadata, ndcg, recommend
from tools.package_skill import build

class CapabilityTests(unittest.TestCase):
    def test_cross_references_and_actual_entry_files(self):
        registry,_,checks,evidence=metadata()
        self.assertEqual({t for r in registry for t in r['legacyTopics']},{'M%02d'%i for i in range(22)})
        runtime={r['id'] for r in json.loads(Path('sources/runtime-v101-lock.json').read_text())['sources']}
        study={r['id'] for r in json.loads(Path('sources/v101-study-index.json').read_text())['observations']}
        for r in registry:
            id=r['id']
            with self.subTest(id=id):
                self.assertLessEqual(set(r['sources']),runtime|study)
                self.assertTrue(Path(checks[id]['entry']).is_file())
                if evidence[id]['record']:self.assertTrue(Path(evidence[id]['record']).is_file())
                self.assertEqual(recommend(id)['results'][0]['unit'],id)
                self.assertFalse(evidence[id]['fullAcceptance'])
        self.assertEqual(sum(len(r['cards']) for r in registry),111)
    def test_evidence_filters_preempt_retrieval(self):
        text='耳朵 瞬移 Verlet'
        self.assertEqual(recommend(text)['status'],'HYPOTHESES_TO_TEST')
        for opts,why in [({'scope':'physical'},'NO_PHYSICAL_EVIDENCE'),({'scope':'independent'},'NO_INDEPENDENT_EVIDENCE'),
                    ({'rights':'redistribute'},'NO_REDISTRIBUTION_PERMISSION'),({'budget_ms':8},'BUDGET_NOT_ESTABLISHED'),
                    ({'today':date(2027,3,1),'max_age_days':7},'STALE_OR_FUTURE_EVIDENCE')]:
            r=recommend(text,**opts);self.assertEqual((r['results'],r['status'],r['constraintExclusions']),([],'UNVERIFIED',{why:37}))
        self.assertEqual(recommend('🪼')['status'],'UNVERIFIED')
        for budget in [-1,math.nan,math.inf]:
            with self.assertRaises(ValueError):recommend(text,budget_ms=budget)
    def test_root_cause_is_discriminated_not_assumed(self):
        cases=[('围巾 FFD 错位 owner','SK06'),('围巾 缓存 失效 污染','SK14'),('围巾 换装 skin','SK04'),
               ('IK 不可达 锚点 双骨','SK07'),('镜头 安全框 硬切','T21'),('麦克风 权限 FFT','T19')]
        for query,want in cases:
            with self.subTest(query=query):
                r=recommend(query);self.assertEqual(r['results'][0]['unit'],want)
                self.assertTrue(r['results'][0]['discriminatingTest']);self.assertFalse(r['results'][0]['signed'])
        self.assertAlmostEqual(ndcg([1,2,0],[2,1,0]),.8597187,places=6)
        self.assertIsNone(ndcg([0,0],[0,0]))
        with self.assertRaises(ValueError):ndcg([math.nan],[1])
    def test_corrupt_graph_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            for p in DIR.glob('*.json'):(tmp/p.name).write_bytes(p.read_bytes())
            p=tmp/'capability-dependency.json';j=json.loads(p.read_bytes());j['SK01']=['T01'];p.write_text(json.dumps(j))
            with self.assertRaisesRegex(ValueError,'cycle'):metadata(tmp)
    def test_extracted_bundle_without_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);build(tmp/'package')
            with zipfile.ZipFile(tmp/'package/animation-expert-skill.zip') as z:
                self.assertIsNone(z.testzip());z.extractall(tmp/'isolated')
            cwd=tmp/'isolated/animation-expert-skill';env=os.environ.copy();env.pop('PYTHONPATH',None)
            out=subprocess.check_output([sys.executable,'-m','tools.advisor','capability','围巾 FFD owner'],cwd=cwd,env=env)
            self.assertEqual(json.loads(out)['results'][0]['unit'],'SK06')
            self.assertTrue((cwd/'sources/v101-study-index.json').is_file())
