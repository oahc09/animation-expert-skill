"""Run all Android evidence collectors against one installed APK per suite."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tools.capture import APK, device_info
from tools.notices import check_apk
from tools.resource_probe import TICKS
from tools.verification import digest


def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n','utf8')


def run(args):
    def identify():
        def shell(*cmd):
            return subprocess.check_output(['adb','-s',args.serial,'shell',*cmd],text=True,timeout=25).strip()
        return device_info(args.serial,shell)

    info=identify()
    print(json.dumps(info),flush=True)
    if args.identify:
        return 0
    notices=check_apk(APK)
    if notices['apk']!=info['build']:
        raise ValueError('APK changed during preflight')
    if args.budgets:
        raw=args.budgets.read_bytes()
        spec=json.loads(raw)
        limits=spec['pssBytes']
        if (spec['device']!=info['device'] or set(limits)!=set(TICKS) or
                not all(type(n) is int and n>0 for n in limits.values())):
            raise ValueError('expected matching device and five positive PSS budgets')
    root=args.out
    root.mkdir(parents=True,exist_ok=True)
    lock=root/'apk.json'
    if not lock.exists():
        with lock.open('x',encoding='utf8') as f:
            json.dump(notices,f,indent=2)
    if json.loads(lock.read_bytes())!=notices:
        raise ValueError('suite already bound to another APK or asset set')
    key=info['device'].rsplit('-',1)[1]
    out=root/key
    out.mkdir()
    budget=[]
    if args.budgets:
        (out/'budgets.json').write_bytes(raw)
        budget=['--budgets',out/'budgets.json']
    report=dict(**info,steps=[],status='INCOMPLETE',files={})
    summary=out/'summary.json'
    save(summary,report)

    def step(name,*cmd,blocked=False):
        if identify()!=info:
            raise ValueError('device or APK changed before '+name)
        print(name,flush=True)
        log=out/(name+'.stdout.log')
        command=list(map(str,cmd))
        with log.open('wb') as f:
            code=subprocess.run([sys.executable,*command],stdout=f,stderr=subprocess.STDOUT).returncode
        report['steps'].append(dict(name=name,command=command,exit=code))
        save(summary,report)
        if code!=0 and not (blocked and code==3):
            raise RuntimeError(f'{name} failed ({code}), see {log}')

    adb=['--serial',args.serial]
    try:
        step('stress','-m','tools.android_stress',*adb,'--cycles',100,'--recreates',20,'--out',out/'stress.json')
        for name,module in [('drag','android_drag'),('budget','android_budget'),('recovery','android_recovery'),
                            ('resources','resource_probe'),('frames','android_pixels')]:
            step(name,'-m','tools.'+module,*adb,'--out',out/name,
                 *(budget if name=='resources' else []),blocked=True)
        traces=['--actual',out/'frames','--reference',out/'reference']
        step('trace','-m','tools.android_trace',*traces)
        step('verify','animctl','verify','--case','all',*traces,'--out',out/'verify',blocked=True)
        if info['physical'] and budget:
            capture=root/'captures'/(key+'.json')
            step('capture','animctl','capture',*adb,'--budget-bytes',limits['D'],'--out',capture)
            report['files'][capture.relative_to(root).as_posix()]=digest(capture)
        else:
            report['captureSkipped']='requires physical hardware and registered budgets'
        if identify()!=info:
            raise ValueError('device or APK changed during suite')
        report['status']='BLOCKED' if ('captureSkipped' in report or
            any(s['exit']==3 for s in report['steps'])) else 'COLLECTED'
    except Exception as error:
        report.update(status='FAIL',error=str(error))
        raise
    finally:
        for path in sorted(out.rglob('*')):
            if path.is_file() and path!=summary and path.suffix in ('.json','.jsonl','.log'):
                report['files'][path.relative_to(root).as_posix()]=digest(path)
        save(summary,report)
    print(report['status'],summary)
    return 3 if report['status']=='BLOCKED' else 0


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--identify',action='store_true')
    parser.add_argument('--budgets',type=Path)
    parser.add_argument('--out',type=Path,default=Path('out/same-build'))
    raise SystemExit(run(parser.parse_args()))
