"""Supplementary evaluation of previously frozen T08 predictions, never a release gate."""
import collections, hashlib, io, json, math, sys, zipfile
from pathlib import Path
import numpy as np

EXPECTED = {
'1_19824535':('DROID',15,'bbde7d4909e82ea4ced54a3b6d340c4d2dc941c80a07e9fe8280b082e3592ace','63f091866eb71ad71805a190bb89644e4fd1eaf894949279f8aba96957bb2a69'),
'2_19824535':('DROID',15,'dea7d096d41b29610851cb78d00c1570b2271dbb1fe55fff31878a246ee9400a','05b3e3dba092d3da040d8f51ebd2655230194bd9895eed7f6716c3ecb1df21a4'),
'bimanual_yam_allenai_02012026-tablebuss-02-2':('YAM',30,'0ac8d25a8f114358afcf5c66e569678606b7b164294fd6b930b80a1933216fce','27c39d68e3a200af8d214ae3e546bfba266411cf885c4c4c684a23e0e3ac7ccd'),
'bimanual_yam_allenai_05012026-plate-cleaning-12':('YAM',30,'7e92f7fcbeb866cb7a486e3d521c64ff7721a2af3280836a657439e11ab76752','847477f79d05719c734c15e47414478fc39ed06697331f7c73a285f54737bd6e')}
def sha(b):return hashlib.sha256(b).hexdigest()
def first(mask):return next((i for i,v in enumerate(mask) if v),None)
def sustain(mask,k):return next((i for i in range(len(mask)-k+1) if all(mask[i:i+k])),None)
def strata(length):return '01-02' if length<=2 else '03-05' if length<=5 else '06-15' if length<=15 else '16+'
def counts(episodes):
 n=len(episodes)
 d={'episodes':n,'correct_at_offset0':sum(e['first_correct_offset']==0 for e in episodes),'correct_eventually':sum(e['first_correct_offset'] is not None for e in episodes),
    'no_correct_before_next_gap_or_end':sum(e['first_correct_offset'] is None for e in episodes),'never_known_in_visible_window':sum(e['first_known_offset'] is None for e in episodes),
    'known_but_never_correct':sum(e['first_known_offset'] is not None and e['first_correct_offset'] is None for e in episodes),
    'first_known_wrong':sum(e['first_known_wrong'] for e in episodes),'wrong_known_before_first_correct':sum(e['wrong_known_before_first_correct'] for e in episodes),
    'wrong_reacquired_source_before_first_correct':sum(e['wrong_reacquired_source_before_first_correct'] for e in episodes),
    'occlusion_frames':sum(e['occlusion_frames'] for e in episodes),'false_known_occlusion_frames':sum(e['false_known_occlusion_frames'] for e in episodes),
    'visible_window_frames':sum(e['visible_window_frames'] for e in episodes),'known_wrong_visible_window_frames':sum(e['known_wrong_visible_window_frames'] for e in episodes),
    'correct_offset_histogram':dict(sorted(collections.Counter(e['first_correct_offset'] for e in episodes if e['first_correct_offset'] is not None).items())),
    'correct_offset_frames':sorted(e['first_correct_offset'] for e in episodes if e['first_correct_offset'] is not None)}
 for k in (2,3):
  d[f'sustain{k}_eligible']=sum(e['visible_window_frames']>=k for e in episodes)
  d[f'sustain{k}_correct']=sum(e[f'sustain{k}_offset'] is not None for e in episodes)
  d[f'sustain{k}_offset_frames']=sorted(e[f'sustain{k}_offset'] for e in episodes if e[f'sustain{k}_offset'] is not None)
  d[f'sustain{k}_offset0']=sum(e[f'sustain{k}_offset']==0 for e in episodes)
 return d

def eval_mode(table,qf,xy,vis):
 episodes=[];terminal=[]
 totals=dict(total=0,visible=0,occluded=0,knownVisible=0,incorrectlyKnownOccluded=0,wrongKnownVisible=0)
 for i,q0 in enumerate(qf):
  q=int(q0);r=table[str(i)]['rows'];assert len(r)==len(vis)-q and r[0]['t']==q and bool(vis[q,i])
  rows={int(x['t']):x for x in r};assert sorted(rows)==list(range(q,len(vis)))
  known={t:rows[t]['xy'] is not None for t in rows}
  correct={}
  for t in range(q+1,len(vis)):
   g=bool(vis[t,i]);k=known[t]
   if k:assert np.asarray(rows[t]['xy']).shape==(2,) and np.isfinite(rows[t]['xy']).all()
   correct[t]=bool(g and k and np.linalg.norm(np.asarray(rows[t]['xy'])-xy[t,i])<=4)
   totals['total']+=1;totals['visible' if g else 'occluded']+=1
   totals['knownVisible']+=g and k;totals['incorrectlyKnownOccluded']+=(not g) and k;totals['wrongKnownVisible']+=g and k and not correct[t]
  t=q+1
  while t<len(vis):
   if vis[t,i]:t+=1;continue
   a=t
   while t<len(vis) and not vis[t,i]:t+=1
   b=t
   hidden=sum(known[v] for v in range(a,b))
   if b==len(vis):
    terminal.append(dict(point=i,occlusion_start=a,occlusion_frames=b-a,false_known_occlusion_frames=hidden));break
   end=b
   while end<len(vis) and vis[end,i]:end+=1
   corrects=[correct[v] for v in range(b,end)];knowns=[known[v] for v in range(b,end)]
   fk=first(knowns);fc=first(corrects);before=range(b,end if fc is None else b+fc)
   wrong_before=[v for v in before if known[v] and not correct[v]]
   episodes.append(dict(point=i,occlusion_start=a,first_visible=b,visible_window_end_exclusive=end,
     occlusion_frames=b-a,visible_window_frames=end-b,false_known_occlusion_frames=hidden,
     first_known_offset=fk,first_correct_offset=fc,sustain2_offset=sustain(corrects,2),sustain3_offset=sustain(corrects,3),
     first_known_wrong=fk is not None and not corrects[fk],
     wrong_known_before_first_correct=bool(wrong_before),
     wrong_reacquired_source_before_first_correct=any(rows[v]['source']=='reacquired' for v in wrong_before),
     known_wrong_visible_window_frames=sum(k and not c for k,c in zip(knowns,corrects)),
     first_known_source=None if fk is None else rows[b+fk]['source']))
   t=end
 totals['terminal_occlusion_episodes']=len(terminal);totals['terminal_occlusion_frames']=sum(e['occlusion_frames'] for e in terminal);totals['terminal_false_known_frames']=sum(e['false_known_occlusion_frames'] for e in terminal)
 assert sum(e['occlusion_frames'] for e in episodes)+totals['terminal_occlusion_frames']==totals['occluded']
 assert sum(e['false_known_occlusion_frames'] for e in episodes)+totals['terminal_false_known_frames']==totals['incorrectlyKnownOccluded']
 return dict(totals=totals,summary=counts(episodes),strata={k:counts([e for e in episodes if strata(e['occlusion_frames'])==k]) for k in ('01-02','03-05','06-15','16+')},episodes=episodes,terminal=terminal)

def run(root):
 archive=root/'Animation-v101-external-validation-closeout-2027-01-01.zip'
 assert sha(archive.read_bytes())=='5d10d12c990d7267ecd0798758c99a286747fcbdc54337775ea20a2cd5f8014c'
 cases={}
 with zipfile.ZipFile(archive) as z:
  for n in z.namelist():
   if not n.startswith('immutable-predictions/'):continue
   with zipfile.ZipFile(io.BytesIO(z.read(n))) as inner:
    for f in inner.namelist():
     if '/video/' not in f or not f.endswith(('predictions-frozen.json','dev-continuous-frozen.json','frozen-predictions.json')):continue
     raw=inner.read(f);rec=json.loads(raw);clip=rec['clip'];parent=f.rsplit('/',1)[0];dev='dev-continuous' in f
     score=json.loads(inner.read(parent+('/dev-continuous-score.json' if dev else '/score.json')))
     assert sha(raw)==score['predictionSHA256'] and sha(raw)==(score['predictionSHA256'] if dev else EXPECTED[clip][3])
     assert score['labelSHA256']==EXPECTED[clip][2]
     k=(clip,'dev' if dev else 'initial');assert k not in cases
     cases[k]=(raw,rec,score)
 assert len(cases)==6
 result={'status':'DEVELOPMENT_DIAGNOSTIC_NOT_SIGNED','referenceCandidate':'1e8bdcdc46f274d5320ef528024ad8359a0cef8a','labelRevision':'bc0dc38cafc0737505c42592401efa342c3f4fa5','thresholdNativePx':4,'definition':'visible episode after a completed contiguous ground-truth occlusion; offset measured from first ground-truth-visible frame; stop at next occlusion or end; 2/3 consecutive correct frames within the visible window; terminal occlusion tracked separately; labels already exposed, no new inference, no acceptance change','clips':{}}
 for clip,(family,fps,labelsha,predsha) in EXPECTED.items():
  raw=(root/'labels'/(clip+'.npz')).read_bytes();assert sha(raw)==labelsha
  with np.load(io.BytesIO(raw),allow_pickle=False) as a:qf,xy,vis=a['query_frames'],a['trajs_2d'],a['visibility']>.5
  rawp,rec,score=cases[clip,'initial'];assert rec['frames']==len(vis) and xy.shape[:2]==vis.shape
  modes=rec['algorithms'].copy();metrics=score['metrics'].copy();candidate_hash=None
  if family=='DROID':
   rawd,d,ds=cases[clip,'dev']
   assert rec['clip']==d['clip'] and rec['videoSHA256']==d['videoSHA256'] and rec['querySHA256']==d['querySHA256'] and rec['nativeSize']==d['nativeSize']
   assert all(d['algorithms'][k]==v for k,v in modes.items())
   assert all(ds['metrics'][k]==v for k,v in metrics.items())
   modes['continuous']=d['algorithms']['continuous'];metrics['continuous']=ds['metrics']['continuous'];candidate_hash=sha(rawd)
  out={'family':family,'frameRate':fps,'frames':len(vis),'points':len(qf),'predictionSHA256':sha(rawp),'devPredictionSHA256':candidate_hash,'labelSHA256':labelsha,'modes':{}}
  for mode,tab in modes.items():
   v=eval_mode(tab,qf,xy,vis);orig=metrics[mode]
   for metric in ('total','visible','occluded','knownVisible','incorrectlyKnownOccluded'):assert v['totals'][metric]==orig[metric],(clip,mode,metric)
   assert v['summary']['episodes']==orig['returnAfterOcclusionCount']
   assert sum(e['first_known_offset']==0 for e in v['episodes'])==orig['returnKnown']
   assert v['summary']['correct_at_offset0']==orig['returnWithin4native']
   out['modes'][mode]=v
  result['clips'][clip]=out
 result['familySummaries']={}
 for family in ('DROID','YAM'):
  rr={}
  for mode in ('legacy','identity','continuous'):
   cs=[v['modes'][mode] for v in result['clips'].values() if v['family']==family];eps=[e for c in cs for e in c['episodes']]
   rr[mode]=dict(summary=counts(eps),strata={k:counts([e for e in eps if strata(e['occlusion_frames'])==k]) for k in ('01-02','03-05','06-15','16+')},totals={k:sum(c['totals'][k] for c in cs) for k in cs[0]['totals']})
  result['familySummaries'][family]=rr
 return result

if __name__=='__main__':
 root=Path(sys.argv[1]);out=root/'diagnostics-private.json'
 with out.open('x') as f:json.dump(run(root),f,indent=2,allow_nan=False);f.write('\n')
