"""Transient fixtures only. Never write to the release evidence directory."""
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools.release import CARDS,REQUIRED,audit,report_ok


class ReleaseTest(unittest.TestCase):
    def test_evidence_integrity(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root=Path(tmp)
            manifest=root/'manifest.json'
            doc=dict(version='1.0.0',authors=['developer'],commit='a'*40,entries=[])
            review=dict(anticipation=4,timing=4,balance=4,followThrough=4,transition=4)
            suite=dict(status='COLLECTED',device='x',build='test',physical=True,files={})
            limits={name:100 for name in ('A','A-rolling','B','C','D')}
            folder=root/'lab'
            folder.mkdir()
            raw=json.dumps(dict(device='x',pssBytes=limits)).encode()
            (folder/'budgets.json').write_bytes(raw)
            def child(name,scope,**data):
                path=folder/name/'report.json'
                path.parent.mkdir()
                path.write_text(json.dumps(dict(device='x',build='test',physical=True,status='PASS',
                                                scope=scope,**data)))
                suite['files'][path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
            sample=dict(sampledPssMax=50,samples=[dict(op='draw',pss=50),dict(op='release',remaining=0,pss=45)]*3)
            child('resources','fixed-checkpoint-recovery',budgetHash=hashlib.sha256(raw).hexdigest(),
                  pssBytes=limits,results={k:sample for k in limits})
            child('drag','touch-without-sensor-permissions',shiftWidths=.17)
            stress=folder/'stress.json'
            stress.write_text(json.dumps(dict(emulator=False,destroyed=True,switches=100,resumes=100,
                                              recreates=20,destroys=21,created=121,released=121,draws=221)))
            suite['files']['lab/stress.json']=hashlib.sha256(stress.read_bytes()).hexdigest()
            child('budget','injected-limits',samples=41,changedByLevel=[0,9,11],
                  capacity=[dict(slots=s,route=r,remaining=0) for s,r in [(3,3),(0,2),(4,0)]])
            child('recovery','asset-recovery',results=[dict(name=n,checks=dict(ok=True),restored='x',control='x')
                                                       for n in ('A36','A36-rolling','A48','B0')])
            for key in sorted(REQUIRED):
                report=dict(version='1.0.0',case=key,status='PASS',issues=[],command=['test'],
                            inputs=dict(actual='sample',reference='control'),samples=1,
                            meta=dict(case=key,build='test',physical=True,path='gpu',device='x'))
                if key in 'ABCD':
                    self.assertFalse(report_ok(key,report,doc['authors'],'tester'))
                    report['samples']={'A':97,'B':211,'C':121,'D':211}[key]
                    self.assertFalse(report_ok(key,dict(report,scope='pixels'),doc['authors'],'tester'))
                if key=='clean-room':
                    report.update(fresh=True,environment='test',log='test',operator='tester',cases=list('ABCD'))
                if key=='cards':
                    report.update(reviewer='tester',cards=[dict(name=n,status='PASS',source='card',notes='reviewed')
                                                          for n in CARDS])
                    self.assertFalse(report_ok(key,dict(report,cards=report['cards'][:-1]),doc['authors'],'tester'))
                if key=='ratings':
                    report['reviews']=[dict(name=n,**review) for n in ('x','y')]
                if key=='benchmark':
                    runs=[dict(group=g,animationMs=dict(p95=1),frameMs=dict(p95=12),over=0,
                               durationUs=60000000,samples=3601,bytes=dict(p100=1024))
                          for g in ['baseline','experiment']*5]
                    report['devices']=[dict(device=n,build='test',assetHash='test',seed=42,results=runs,
                                            physical=True,refreshHz=60,budgetBytes=2048)
                                       for n in ('x','y')]
                path=root/(key+'.json')
                if key in ('M17','resources','recovery'):
                    path=folder/'summary.json'
                    report=suite
                path.write_text(json.dumps(report))
                doc['entries'].append(dict(id=key,status='PASS',reviewer='tester',commit=doc['commit'],
                    expected='test',actual='test',tests=['test'],path=path.relative_to(root).as_posix(),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            manifest.write_text(json.dumps(doc))
            self.assertEqual(audit(manifest),0)
            (folder/'budgets.json').write_bytes(raw+b' ')
            self.assertEqual(audit(manifest),1)
            (folder/'budgets.json').write_bytes(raw)
            evidence=root/'M21.json'
            row=next(e for e in doc['entries'] if e['id']=='M21')
            row['status']='BLOCKED'
            manifest.write_text(json.dumps(doc))
            self.assertEqual(audit(manifest),3)
            original=evidence.read_bytes()
            evidence.write_text('changed draft')
            self.assertEqual(audit(manifest),1)
            evidence.write_bytes(original)
            row['status']='PASS'
            manifest.write_text(json.dumps(doc))
            evidence.unlink()
            self.assertEqual(audit(manifest),3)
            evidence.write_text('changed')
            self.assertEqual(audit(manifest),1)
            doc['entries']=[e for e in doc['entries'] if e['id']!='M21']
            manifest.write_text(json.dumps(doc))
            self.assertEqual(audit(manifest),3)
            doc['entries'][0]['commit']='b'*40
            manifest.write_text(json.dumps(doc))
            self.assertEqual(audit(manifest),1)
