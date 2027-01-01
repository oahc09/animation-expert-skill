"""Audit source-authored silent motion curves without bundling the asset, Core, textures or audio."""
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
from tools.motion3_clip import compile_clip,write_parameter

SOURCE_BLOB='f28938b1d0a1c4c8ac8a4539893df9c7ad835ff1'
def oracle(raw,t):
    # Separate decoder, linear scan + recursive de Casteljau. Covers this *restricted* source asset.
    seq=iter(raw['Segments']);first=(next(seq),next(seq));last=first
    if t<first[0]:return first[1]
    for tag in seq:
        vals=[(next(seq),next(seq)) for _ in range(3 if tag==1 else 1)]
        end=vals[-1]
        if t<end[0]:
            if tag==2:return last[1]
            if tag==3:return end[1]
            u=max(0,min(1,(t-last[0])/(end[0]-last[0])));v=[y for x,y in [last]+vals]
            while len(v)>1:v=[(1-u)*a+u*b for a,b in zip(v,v[1:])]
            return v[0]
        last=end
    return last[1]
def run(path,out):
    buf=path.read_bytes();sha=hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()
    if sha!=SOURCE_BLOB:raise ValueError('unexpected official silent motion')
    g=json.loads(buf);curves=compile_clip(g)
    if not g['Meta']['AreBeziersRestricted']:raise ValueError('oracle only covers restricted source sample')
    rows=[];mn=0.;samples=0;outside=0
    for raw in g['Curves']:
        key=(raw['Target'],raw['Id']);c=curves[key];times=sorted(set([i/60 for i in range(601)]+[v+b for v in c.ends for b in (-1e-7,0.,1e-7)]+[-.25,10.25]))
        maximum=0.
        for t in times:
            got=c.sample(t);expected=oracle(raw,t);maximum=max(maximum,abs(got-expected))
            if abs(got-expected)>1e-10:raise AssertionError((key,t,got,expected))
            samples+=1
        mn=max(mn,maximum);rows.append(dict(target=key[0],id=key[1],segments=len(c.segments),samples=len(times),maxScalarError=maximum))
    # Authored thresholds for this regression; do not label them as the original .moc3 parameter limits.
    c=curves[('Parameter','ParamAngleX')];raws=[c.sample(i/60) for i in range(601)]
    differences=[abs(write_parameter(0,v,.50,-4,4,mode='motion')-write_parameter(0,v,.50,-4,4)) for v in raws]
    writeTest=dict(parameter='ParamAngleX',fixtureLimits=[-4,4],weight=.5,rawMin=min(raws),rawMax=max(raws),different=sum(d>1e-8 for d in differences),maxDifference=max(differences))
    if writeTest['different']==0:raise AssertionError('sample never distinguished clamp/fade order')
    report=dict(sourceBlob=sha,sha256=hashlib.sha256(buf).hexdigest(),sourceBytes=len(buf),meta=g['Meta'],types=dict(Counter(v['Target'] for v in g['Curves'])),oracleSamples=samples,maxScalarError=mn,sourceModelLimits='NOT_AVAILABLE_IN_MOTION_FILE',guard=writeTest,rows=rows)
    if out.exists():raise FileExistsError(out)
    out.mkdir(parents=True);(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--motion',required=True,type=Path);p.add_argument('--out',required=True,type=Path);args=p.parse_args();r=run(args.motion,args.out);print(r['oracleSamples'],r['maxScalarError'],r['guard'])
