"""Replay labeled mono PCM16 recordings through the actual shipping web adapter; export derived counts only."""
import argparse,hashlib,json,subprocess,wave
from pathlib import Path
from tools.routing import ROOT
LABELS=('speech','blow','wind','silence','covered')

def evaluate(manifest,out):
    d=json.loads(manifest.read_bytes());clips=d['clips']
    if not clips:raise ValueError('empty corpus')
    ids=set();digests=set();matrix={k:{'positive':0,'negative':0} for k in LABELS};records=[]
    for c in clips:
        key=c['id'];label=c['label']
        if not key or key in ids or label not in LABELS:raise ValueError('duplicate ID or invalid recording label')
        ids.add(key);path=manifest.parent/c['file']
        with wave.open(str(path),'rb') as w:
            if (w.getnchannels(),w.getsampwidth(),w.getcomptype())!=(1,2,'NONE'):raise ValueError('only uncompressed mono PCM16 files are supported')
            rate=w.getframerate();count=w.getnframes();buf=w.readframes(count)
        if len(buf)!=2*count:raise ValueError('truncated PCM')
        digest=hashlib.sha256(rate.to_bytes(4,'little')+buf).hexdigest()
        if digest in digests:raise ValueError('duplicate audio in corpus')
        digests.add(digest)
        # Decision timestamps derived by the normal product implementation, no corpus-specific thresholds.
        worker=ROOT/'adapters/web/score-signal-pcm.mjs'
        data=json.loads(subprocess.run(['node',str(worker),str(rate)],input=buf,capture_output=True,check=True).stdout)
        events=[e['seconds'] for e in data['events'] if e['kind']=='blow'];detected=bool(events)
        matrix[label]['positive' if detected else 'negative']+=1
        records.append(dict(id=key,label=label,group=c.get('group'),device=c.get('device'),pcmRateSHA256=digest,rateHz=rate,seconds=count/rate,windows=data['windows'],blowTimes=events))
    pos=matrix['blow'];p=pos['positive']+pos['negative'];fp=sum(v['positive'] for k,v in matrix.items() if k!='blow');n=len(clips)-p
    result=dict(scope='single-clip microphone-event replay; no measured microphone or display latency; no automatic independent acceptance',window=256,hop=128,counts=matrix,positiveClips=p,negativeClips=n,missFraction=None if not p else pos['negative']/p,falseAlarmFraction=None if not n else fp/n,unknownDeviceClips=sum(not r['device'] for r in records),unknownGroupClips=sum(not r['group'] for r in records),records=records)
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('--out',required=True,type=Path);args=p.parse_args();r=evaluate(args.manifest,args.out);print(json.dumps({k:v for k,v in r.items() if k!='records'}))
