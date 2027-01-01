"""Check a frozen evidence bundle without rewriting reports."""
import hashlib
import json
import re
from collections import Counter

REQUIRED={f'M{i:02}' for i in range(22)} | set('ABCD') | {
    'benchmark','licenses','cards','resources','ratings','clean-room','recovery'}
SAMPLES={'A':97,'B':211,'C':121,'D':211}
CARDS={'DQS','FABRIK','Motion Matching','VAT','群体动画','动作生成','完整 AE 导入','完整 Rive 导入'}


def nonempty(s):
    return isinstance(s,str) and bool(s.strip())


def report_ok(key,data,authors,reviewer):
    if data['status']!='PASS' or data.get('scope')=='motion':
        return False
    if key in set('ABCD')|{'benchmark'}:
        if (data['case']!=key or data['version']!='1.0.0' or data['issues'] or
                not data['command'] or not data['inputs'] or data['samples']<1):
            return False
        if key=='benchmark':
            devices=data['devices']
            return (len({d['device'] for d in devices})==len(devices)>=2
                    and len({(d['build'],d['assetHash'],d['seed']) for d in devices})==1
                    and all(d['physical'] is True and abs(d['refreshHz']-60)<.01
                            and [r['group'] for r in d['results']]==['baseline','experiment']*5
                            and all(r['durationUs']>=59983000 and r['samples']>=2
                                    and 0<r['bytes']['p100']<=d['budgetBytes']
                                    and r['animationMs']['p95']<=2 and r['frameMs']['p95']<=16.67
                                    and r['over']<=.05 for r in d['results']) for d in devices))
        return (data.get('scope','all')=='all' and data['samples']==SAMPLES[key]
                and data['meta']['path']=='gpu' and nonempty(data['meta']['device'])
                and data['inputs']['actual']!=data['inputs']['reference'] and data['meta']['build']
                and data['meta']['case']==key and data['meta']['physical'] is True)
    if key=='clean-room':
        return (data['operator']==reviewer and reviewer not in authors and data['fresh'] is True
                and data['environment'] and nonempty(data['log']) and set(data['cases'])==set('ABCD'))
    if key=='cards':
        rows=data['cards']
        return (data['reviewer']==reviewer and len(rows)==len(CARDS) and {r['name'] for r in rows}==CARDS
                and all(r['status']=='PASS' and nonempty(r['source']) and nonempty(r['notes']) for r in rows))
    if key=='ratings':
        a,b=data['reviews']
        if not all(nonempty(r['name']) for r in (a,b)) or a['name']==b['name']:
            return False
        for item in ('anticipation','timing','balance','followThrough','transition'):
            x,y=a[item],b[item]
            if not all(type(v) is int and 1<=v<=5 for v in (x,y)) or x+y<6:
                return False
            if abs(x-y)>=2 and not nonempty(data['rechecked'].get(item)):
                return False
    return True


def suite_build(key,file):
    summary=json.loads(file.read_bytes())
    if summary['status']!='COLLECTED' or summary['physical'] is not True or not nonempty(summary['device']):
        raise ValueError('physical device collection required')
    def child(name,scope):
        path=file.parent/name/'report.json'
        raw=path.read_bytes()
        expected=summary['files'][path.relative_to(file.parent.parent).as_posix()]
        data=json.loads(raw)
        if (hashlib.sha256(raw).hexdigest()!=expected or data['status']!='PASS' or data['scope']!=scope
                or data['physical'] is not True or data['device']!=summary['device']
                or data['build']!=summary['build'] or data.get('issues') or data.get('blocked')):
            raise ValueError('invalid device report '+name)
        return data
    if key=='M17':
        path=file.parent/'stress.json'
        raw=path.read_bytes()
        stress=json.loads(raw)
        drag=child('drag','touch-without-sensor-permissions')
        if (hashlib.sha256(raw).hexdigest()!=summary['files'][path.relative_to(file.parent.parent).as_posix()]
                or stress['emulator'] is not False or stress['destroyed'] is not True
                or stress['switches']<100 or stress['resumes']<100 or stress['recreates']<20
                or stress['destroys']!=stress['recreates']+1
                or stress['created']!=stress['resumes']+stress['destroys']
                or stress['released']!=stress['created'] or stress['draws']!=stress['created']+stress['switches']
                or not drag['shiftWidths']>=.1):
            raise ValueError('lifecycle or touch check failed')
    elif key=='resources':
        data=child('resources','fixed-checkpoint-recovery')
        raw=(file.parent/'budgets.json').read_bytes()
        spec=json.loads(raw)
        if (hashlib.sha256(raw).hexdigest()!=data['budgetHash'] or spec['device']!=summary['device']
                or spec['pssBytes']!=data['pssBytes'] or set(data['results'])!={'A','A-rolling','B','C','D'}):
            raise ValueError('missing or mismatched budget')
        for name,result in data['results'].items():
            rows=result['samples']
            if (not 0<result['sampledPssMax']<=spec['pssBytes'][name]
                    or result['sampledPssMax']!=max(r['pss'] for r in rows)
                    or [r['op'] for r in rows]!=['draw','release']*3
                    or any(r['remaining'] for r in rows if r['op']=='release')):
                raise ValueError('resource check failed')
    else:
        rows=child('recovery','asset-recovery')['results']
        gpu=child('budget','injected-limits')
        if ([r['name'] for r in rows]!=['A36','A36-rolling','A48','B0']
                or any(not r['checks'] or not all(r['checks'].values()) or r['restored']!=r['control'] for r in rows)
                or gpu['samples']!=41 or gpu['changedByLevel'][0]!=0
                or {(r['slots'],r['route'],r['remaining']) for r in gpu['capacity']}!={(3,3,0),(0,2,0),(4,0,0)}):
            raise ValueError('recovery check failed')
    if not nonempty(summary['build']):
        raise ValueError('missing build')
    return summary['build']


def audit(path):
    doc=json.loads(path.read_text('utf8'))
    root=path.resolve().parent
    entries=doc['entries']
    ids=[e['id'] for e in entries]
    if doc['version']!='1.0.0' or len(ids)!=len(set(ids)) or set(ids)-REQUIRED:
        raise ValueError('invalid version or duplicate/unknown evidence ID')
    authors=doc['authors']
    if not isinstance(authors,list) or not all(map(nonempty,authors)):
        raise ValueError('invalid author list')
    commit=doc['commit']
    states={k:'NOT_RUN' for k in REQUIRED}
    builds={}
    if not re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?',commit) or not authors:
        states['source']='BLOCKED'
    for e in entries:
        key=e['id']
        state=e['status']
        if state not in ('NOT_RUN','PASS','FAIL','BLOCKED'):
            raise ValueError('invalid status '+key)
        states[key]=state
        if state!='PASS':
            # Draft evidence still needs integrity checks, without promoting its status.
            if state!='FAIL' and (e.get('path') or e.get('sha256')):
                file=(root/e['path']).resolve()
                if not file.is_relative_to(root) or not file.is_file() or not file.stat().st_size:
                    states[key]='FAIL'
                elif hashlib.sha256(file.read_bytes()).hexdigest()!=e.get('sha256'):
                    states[key]='FAIL'
            continue
        if (not all(nonempty(e.get(k)) for k in ('commit','reviewer','expected','actual','path','sha256'))
                or not isinstance(e.get('tests'),list) or not e['tests'] or not all(map(nonempty,e['tests']))):
            states[key]='BLOCKED'
            continue
        file=(root/e['path']).resolve()
        if not file.is_relative_to(root) or e['commit']!=commit:
            states[key]='FAIL'
        elif not file.is_file() or not file.stat().st_size:
            states[key]='BLOCKED'
        elif hashlib.sha256(file.read_bytes()).hexdigest()!=e['sha256']:
            states[key]='FAIL'
        elif key in {'M17','resources','recovery'}:
            try:
                builds[key]=suite_build(key,file)
            except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError):
                states[key]='FAIL'
        elif key in set('ABCD')|{'benchmark','ratings','clean-room','cards'}:
            try:
                report=json.loads(file.read_text('utf8'))
                if not report_ok(key,report,authors,e['reviewer']):
                    states[key]='FAIL'
                elif key in SAMPLES or key=='benchmark':
                    build=report['devices'][0]['build'] if key=='benchmark' else report['meta']['build']
                    if not nonempty(build):
                        states[key]='FAIL'
                    else:
                        builds[key]=build
            except (ValueError,KeyError,TypeError,AttributeError):
                states[key]='FAIL'
    if len(set(builds.values()))>1:
        for key in builds:
            states[key]='FAIL'
    counts=Counter(states.values())
    for state in ('PASS','FAIL','BLOCKED','NOT_RUN'):
        print(state,counts[state],' '.join(sorted(k for k,v in states.items() if v==state)))
    return 1 if counts['FAIL'] else 3 if counts['BLOCKED'] or counts['NOT_RUN'] else 0
