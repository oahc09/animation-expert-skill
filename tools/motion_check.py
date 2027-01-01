"""Numerical verification only. Isolated from visual and physical-device approval."""
import hashlib
import json
import math
from pathlib import Path
import sys

from tools import oracle_a,oracle_motion
from tools.verification import digest,finish,issue,rotation


def reference(case):
    if case=='A':
        for f in oracle_a.sequence():
            del f['image']
            f['uploadedGeneration']=f['generation']
            yield f
    elif case=='C':
        yield from oracle_motion.biped_frames()
    else:
        yield from oracle_motion.sheep_frames(case=='D')


def check_frame(report,expected,frame,compressed):
    at=expected['atUs']
    def limit(key,error,bound,name):
        if not math.isfinite(error):
            raise ValueError('nonfinite '+name)
        if error>report['maxima'].get(key,{}).get('value',-1):
            report['maxima'][key]=dict(value=error,atUs=at,element=name)
        if error>bound:
            issue(report,'FAIL',key,at,element=name,error=error,limit=bound)

    for field,value in expected.items():
        if field not in frame:
            issue(report,'BLOCKED','missing '+field,at)
            continue
        got=frame[field]
        if field in ('roots','joints','keypoints'):
            if got.keys()!=value.keys():
                issue(report,'FAIL',field+' set',at)
                continue
            for key,ref in value.items():
                obj=got[key]
                if field=='keypoints':
                    limit('keypointPx',math.dist(ref,obj),1,key)
                    continue
                measured=obj['q']
                if not math.isclose(math.hypot(*measured),1,abs_tol=1e-6):
                    issue(report,'FAIL','nonunit rotation',at,element=key)
                    continue
                # Only C's shoulder track and its descendants carry lossy arm motion.
                lossy=compressed and key.endswith(('Shoulder','Elbow','Hand'))
                group='arm' if lossy else ('root' if field=='roots' else 'joint')
                limit(group+'M',math.dist(ref['p'],obj['p']),.001 if lossy else 1e-5,key)
                limit(group+'Deg',rotation(ref['q'],measured),.1 if lossy else .01,key)
        elif field=='wind':
            limit('wind',abs(value-got),1e-8,field)
        elif field=='particles':
            if len(got)!=len(value):
                issue(report,'FAIL','particle count',at)
                continue
            for i,(a,b) in enumerate(zip(value,got)):
                limit('particle',math.dist(a,b),1e-8,str(i))
        elif type(value)!=type(got) or value!=got:
            issue(report,'FAIL',field,at,expected=value,observed=got)


def verify_motion(case,actual,out):
    report=dict(version='1.0.0',case=case,scope='motion',command=sys.argv,
                status='PASS',samples=0,issues=[],inputs={},maxima={})
    at=None
    try:
        source=Path(oracle_a.__file__ if case=='A' else oracle_motion.__file__)
        trace=actual/'trace.json'
        report['inputs'].update(actual=digest(trace),oracle=digest(source),rig=digest(Path('cases/lamb.json')))
        doc=json.loads(trace.read_text('utf8'))
        meta=doc['meta']
        expected_hash=json.loads(Path('fixtures/input-A/layout.json').read_text('utf8'))['assetHash']
        if (meta['case']!=case or meta['path']!='cpu' or meta['seedId']!='42' or
                meta['assetHash']!=expected_hash or not meta['build'] or
                meta['disabled'] not in (('none','compression') if case=='C' else ('none',))):
            raise ValueError('requires matching seed 42 CPU assets and enabled layers')
        report['build']=meta['build']
        report['disabled']=meta['disabled']
        rows=list(reference(case))
        report['inputs']['reference']=hashlib.sha256(json.dumps(rows,sort_keys=True,allow_nan=False).encode()).hexdigest()
        if len(rows)!=len(doc['frames']):
            issue(report,'FAIL','frame count',expected=len(rows),observed=len(doc['frames']))
        for expected,frame in zip(rows,doc['frames']):
            at=expected['atUs']
            report['samples']+=1
            check_frame(report,expected,frame,case=='C' and meta['disabled']=='none')
            if report['issues']:
                break
    except (FileNotFoundError,KeyError) as error:
        issue(report,'BLOCKED',str(error),at)
    except (TypeError,ValueError,AttributeError,OverflowError) as error:
        issue(report,'FAIL',str(error),at)
    return finish(out,report)
