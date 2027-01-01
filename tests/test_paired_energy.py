import csv,json,tempfile,unittest
from pathlib import Path
from tools.paired_energy import audit,digest
def setup(d):
    spec={'schema':'animation-energy-pair/1','synthetic':True,'maxPowerGapMs':1100,'inputAlignmentToleranceMs':2,'absoluteMeterUncertaintyMw':5,'phases':[{'name':'interactive','fromMs':0,'toMs':600000},{'name':'idle','fromMs':600000,'toMs':1800000}]}
    for mode in ('baseline','adaptive'):
        p=d/(mode+'-power.csv');e=d/(mode+'-events.csv');o=100000004 if mode=='adaptive' else 0
        with p.open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['elapsedNs','milliwatts']);w.writerows((o+i*10**9,1000 if mode=='baseline' else 800) for i in range(1801))
        with e.open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['id','action','inputNs','presentNs','periodNs'])
            for j in range(20):
                n=o+(j+1)*10**9;w.writerow((str(j),'tap',n,n+(5_000_000 if mode=='baseline' else 7_000_000),16_666_667 if j<10 else 8_333_333))
        spec[mode]={'condition':dict.fromkeys(('deviceStudyId','build','fixture','viewport','brightness','network','instrument','calibration','clockAlignment','inputScript','supply'),'synthetic-test'),'startNs':o,'presentationSource':'SurfaceFlinger FrameTimeline','power':{'path':p.name,'sha256':digest(p)},'events':{'path':e.name,'sha256':digest(e)}}
    commands=d/'commands.csv'
    with commands.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['id','action','relativeInputNs']);w.writerows((str(j),'tap',(j+1)*10**9) for j in range(20))
    spec['commands']={'path':commands.name,'sha256':digest(commands)}
    path=d/'protocol.json';path.write_text(json.dumps(spec));return path,spec
class TestPairedEnergy(unittest.TestCase):
    def test_integrates_joules_and_separates_60_from_120_hz(self):
        with tempfile.TemporaryDirectory() as wd:
            p,s=setup(Path(wd));r=audit(p);self.assertTrue(r['synthetic']);self.assertLess(max(abs(x-y) for x,y in zip(r['totalJoules'],[1800,1440])),1e-9);self.assertAlmostEqual(r['idleSavingJoules'],240,places=9);self.assertEqual(r['combinedWorstCaseInstrumentBoundJoules'],12);self.assertTrue(r['savingExceedsMeterBound']);self.assertEqual(len(r['latencyByAdaptivePeriodNs']),2)
            self.assertTrue(all(v['withinOnePeriod'] and v['deltaMs']==2 for v in r['latencyByAdaptivePeriodNs'].values()))
    def test_missing_event_digest_and_callback_substitution_fail(self):
        with tempfile.TemporaryDirectory() as wd:
            d=Path(wd);p,s=setup(d);e=d/s['adaptive']['events']['path'];e.write_text('\n'.join(e.read_text().splitlines()[:-1])+'\n')
            with self.assertRaisesRegex(ValueError,'changed raw'):audit(p)
            s['adaptive']['events']['sha256']=digest(e);p.write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError,'identities/order'):audit(p)
            s['adaptive']['presentationSource']='UI callback';p.write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError,'actual presentation'):audit(p)
    def test_uncertainty_or_slow_small_refresh_cohort_cannot_pass(self):
        with tempfile.TemporaryDirectory() as wd:
            d=Path(wd);p,s=setup(d);e=d/s['adaptive']['events']['path'];rows=e.read_text().splitlines();parts=rows[-1].split(',');parts[3]=str(int(parts[2])+55_000_000);rows[-1]=','.join(parts);e.write_text('\n'.join(rows)+'\n');s['adaptive']['events']['sha256']=digest(e);s['absoluteMeterUncertaintyMw']=200;p.write_text(json.dumps(s));r=audit(p)
            self.assertFalse(r['savingExceedsMeterBound']);self.assertTrue(r['latencyByAdaptivePeriodNs']['16666667']['withinOnePeriod']);self.assertFalse(r['latencyByAdaptivePeriodNs']['8333333']['withinOnePeriod'])
    def test_short_or_misaligned_run_is_invalid(self):
        with tempfile.TemporaryDirectory() as wd:
            p,s=setup(Path(wd));s['phases'][-1]['toMs']=1799999;p.write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError,'30 min'):audit(p)
            s['adaptive']['condition']['brightness']='different';p.write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError,'conditions'):audit(p)
    def test_dropping_same_input_from_both_runs_is_not_equal_work(self):
        with tempfile.TemporaryDirectory() as wd:
            d=Path(wd);p,s=setup(d)
            for mode in ('baseline','adaptive'):
                e=d/s[mode]['events']['path'];e.write_text('\n'.join(e.read_text().splitlines()[:-1])+'\n');s[mode]['events']['sha256']=digest(e)
            p.write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError,'frozen command ledger'):audit(p)
