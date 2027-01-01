"""Validate raw per-frame Android benchmark captures; never substitute host timings."""
import json
import math
import re
from pathlib import Path
import subprocess
import sys

from tools.verification import finish,issue,digest


def stats(values):
    values=sorted(values)
    return {f'p{p}':values[math.ceil(p*len(values)/100)-1] for p in (50,95,99,100)}


def validate_recording(data,path,report):
    """Reparse the raw EGL records. Keep CPU diagnostics even if presentation is missing."""
    from tools.capture import parse_csv
    if data['clock']!='EGL_ANDROID_get_frame_timestamps':
        raise ValueError('unsupported display clock')
    diagnostics=[]
    report.setdefault('diagnostics',{})[path.name]=dict(device=data['device'],driver=data['driver'],
        build=data['build'],assetHash=data['assetHash'],physical=data['physical'],runs=diagnostics)
    tokens=set()
    for i,run in enumerate(data['runs']):
        token=run['token']
        if not re.fullmatch(r'bench[0-9a-f]{16}',token) or token in tokens:
            raise ValueError('invalid or repeated capture token')
        tokens.add(token)
        raw=path.parent/(path.stem+'-raw')/(token+'.csv')
        original=parse_csv(raw.read_bytes(),token,bool(i%2))
        if any(run[k]!=v for k,v in original.items()):
            raise ValueError('raw capture mismatch '+token)
        if original['rawHash'] in report['inputs'].values():
            raise ValueError('duplicate raw capture')
        report['inputs'][raw.relative_to(path.parent).as_posix()]=original['rawHash']
        frames=run['frames']
        missing=sum(f['presentMs'] is None or f['frameMs'] is None for f in frames)
        diagnostics.append(dict(group=run['group'],samples=len(frames),missingTiming=missing,
            uploadBytes=sum(f['uploadBytes'] for f in frames),
            animationMs=stats([f['animationMs'] for f in frames]),uploadMs=stats([f['uploadMs'] for f in frames]),
            pssBytes=stats([f['bytes'] for f in frames])))
        if missing or not run['egl']:
            issue(report,'BLOCKED','missing EGL presentation or completion timestamps',run=i,file=path.name)
        elif (any(not f['startNs']<=f['completeNs']<=f['presentNs'] for f in frames)
              or any(a['frameId']>=b['frameId'] or a['startNs']>=b['startNs'] for a,b in zip(frames,frames[1:]))):
            issue(report,'BLOCKED','inconsistent EGL sequence',run=i,file=path.name)
        if (run['driver']!=data['driver'] or run['warmupSeconds']<15 or
                any(not abs(run[key]-60)<.01 for key in ('refreshHz','endRefreshHz')) or
                run['power']!=data['power'] or run['charging']!=run['endCharging'] or
                run['charging']!=data['runs'][0]['charging'] or not math.isfinite(run['startTemperatureC'])):
            issue(report,'BLOCKED','inconsistent environment or warmup',run=i,file=path.name)


def measure(folder,out,runs,seconds):
    report=dict(version='1.0.0',case='benchmark',status='PASS',inputs={},issues=[],samples=0,
                command=sys.argv,devices=[])
    files=sorted(folder.glob('*.json'))
    if not files:
        issue(report,'BLOCKED','missing Android captures',connected=[s for s in subprocess.run(
              ['adb','devices'],capture_output=True,text=True).stdout.splitlines()[1:] if s.strip()])
    seen=set()
    for path in files:
        report['inputs'][path.name]=digest(path)
        try:
            data=json.loads(path.read_text('utf8'))
            fields=['device','soc','os','driver','build','power','case','refreshHz','budgetBytes','physical',
                    'seed','assetHash','warmupSeconds','load','runs']
            if any(k not in data or data[k] in (None,'') for k in fields):
                raise KeyError('incomplete metadata')
            if 'clock' in data:
                validate_recording(data,path,report)
            else:
                issue(report,'BLOCKED','legacy data without raw presentation evidence',file=path.name)
            if data['physical'] is not True or 'swiftshader' in data['driver'].lower():
                issue(report,'BLOCKED','requires physical Android hardware',file=path.name)
                continue
            if (data['device'] in seen or data['case']!='D'
                    or not data['warmupSeconds']>=15 or not abs(data['refreshHz']-60)<.01
                    or type(data['budgetBytes']) is not int or data['budgetBytes']<=0
                    or data['load']!=dict(bones2d=20,bones3d=64,vertices=10000,backgroundFps=30)
                    or len(data['runs'])!=2*runs):
                raise KeyError('unqualified device, workload or run count')
            seen.add(data['device'])
            results=[]
            report['devices'].append(dict(device=data['device'],build=data['build'],physical=True,
                                          budgetBytes=data['budgetBytes'],refreshHz=data['refreshHz'],
                                          assetHash=data['assetHash'],seed=data['seed'],results=results))
            for i,run in enumerate(data['runs']):
                samples=run['frames']
                times=[int(s['atUs']) for s in samples]
                group='baseline' if i%2==0 else 'experiment'
                if (run['group']!=group or run['throttled'] is not False or
                        not math.isfinite(run['temperatureC']) or len(samples)<2 or
                        times[-1]-times[0]<seconds*1000000-17000 or
                        any(a>=b for a,b in zip(times,times[1:]))):
                    raise KeyError('run order, time span or thermal state')
                result=dict(group=group,samples=len(samples),durationUs=times[-1]-times[0])
                for key in ['animationMs','constraintMs','decodeMs','uploadMs','gpuMs','frameMs','presentMs','bytes']:
                    values=[s[key] for s in samples]
                    if key=='gpuMs' and all(v is None for v in values):
                        result[key]='missing'
                        continue
                    if not all(v is not None and math.isfinite(v) and v>=0 for v in values):
                        raise KeyError('invalid '+key)
                    result[key]=stats(values)
                if any(s['bytes']<=0 or s['presentMs']<=0 or s['frameMs']<=0 or
                       s['constraintMs']>s['animationMs'] for s in samples):
                    raise KeyError('missing memory or timing')
                if any(abs((b-a)/1000-s['presentMs'])>.1 for a,b,s in zip(times,times[1:],samples[1:])):
                    raise KeyError('presentation intervals disagree with timestamps')
                result['over']=sum(s['presentMs']>16.667 for s in samples)/len(samples)
                if (result['animationMs']['p95']>2 or result['frameMs']['p95']>16.67 or
                        result['over']>.05 or result['bytes']['p100']>data['budgetBytes']):
                    issue(report,'FAIL','budget exceeded',device=data['device'],run=i)
                results.append(result)
                report['samples']+=len(samples)
        except (OSError,TypeError,ValueError,KeyError,AttributeError,IndexError) as error:
            issue(report,'BLOCKED',str(error),file=path.name)
    if len(seen)<2 or runs<5 or seconds<60:
        issue(report,'BLOCKED','requires two physical devices and 5 paired runs of 60s')
    if len({(d['build'],d['assetHash'],d['seed']) for d in report['devices']})>1:
        issue(report,'BLOCKED','mixed builds, assets or seeds')
    return finish(out,report)
