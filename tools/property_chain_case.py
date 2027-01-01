"""Audit outgoing ownership over actual authored rotation-property sets; no vendor runtime required."""
import argparse,collections,hashlib,itertools,json
from pathlib import Path
from tools.property_chain import outgoing
BLOB='17fc3ae8a2c6762497cf28bd00b68011bfe7efe5'
def audit(path):
 raw=path.read_bytes()
 if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=BLOB:raise ValueError('expected pinned source')
 d=json.loads(raw);keys={n:{'rotate/'+b for b,v in d['animations'][n]['bones'].items() if 'rotate' in v} for n in ('jump','roar','walk')};out=[];total=wrong=0
 for a,b,c in itertools.permutations(keys):
  sets=[keys[n] for n in (a,b,c)];stats=collections.Counter();samples={}
  # Deliberately different progress: immediate predecessor is late but the interruption is young.
  entries=[dict(name=n,keys=sorted(keys[n]),age=age,duration=1,alpha=1,interrupt=1,eventThreshold=.5) for n,age in zip((a,b,c),(1,.8,.2))]
  got=outgoing(entries)
  for row in got['outgoing']:
   k=row['property']
   if row['from']==a:
    if k in sets[0]-sets[1]:mode='first';weight=.2
    elif k in (sets[0]&sets[1])-sets[2]:mode='hold-mix';weight=.8
    else:mode='hold-first';weight=1
    naive=.2
   else:
    if k in sets[0]&sets[1]:mode='subsequent';weight=.8
    elif k in sets[1]&sets[2]:mode='hold-first';weight=1
    else:mode='first';weight=.8
    naive=.8
   assert mode==row['mode'] and abs(row['alpha']-weight)<1e-12
   wrong+=abs(naive-weight)>1e-12;total+=1;stats[mode]+=1;samples.setdefault(mode,row)
  out.append({'order':[a,b,c],'outgoingPropertyWrites':len(got['outgoing']),'distribution':dict(stats),'examples':samples})
 return {'sourceGitBlob':BLOB,'sourceFile':'examples/raptor/export/raptor-pro.json','scalarRotationChannels':{n:len(v) for n,v in keys.items()},'totalOutgoingWrites':total,'allFadeImmediatelyDisagreements':wrong,'sequences':out,'scope':'Actual continuous rotation write-set ownership over three tagged source clips, controlled mixing times. Not a complete commercial runtime, an interpolated vendor image, or general attachment/event playback.'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 if a.source.resolve()==a.out.resolve():raise ValueError('choose a separate output')
 r=audit(a.source);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2)+'\n');print(r['totalOutgoingWrites'],r['allFadeImmediatelyDisagreements'])
