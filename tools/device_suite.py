"""Run all Android evidence collectors against one installed APK per suite."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tools.capture import APK, device_info
from tools.device_privacy import redact, short_id
from tools.notices import check_apk
from tools.resource_probe import TICKS
from tools.verification import digest


def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n','utf8')


def run(args):
    def identify():
        def shell(*cmd):
            return subprocess.check_output(['adb','-s',args.serial,'shell',*cmd],text=True,stderr=subprocess.STDOUT,timeout=25).strip()
        info=device_info(args.serial,shell)
        return {k:redact(v,args.serial) if isinstance(v,str) else v for k,v in info.items()}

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
        # Redact the transcript before persisting it; keep the actual argv for execution.
        raw_id=args.serial.encode('utf8')
        alias=short_id(args.serial).encode('ascii')
        with log.open('wb') as f, subprocess.Popen([sys.executable,*command],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
            for line in proc.stdout:
                f.write(line.replace(raw_id,alias))
            code=proc.wait()
        report['steps'].append(dict(name=name,command=[redact(arg,args.serial) for arg in command],exit=code))
        save(summary,report)
        if code!=0 and not (blocked and code==3):
            raise RuntimeError(f'{name} failed ({code}), see {redact(str(log),args.serial)}')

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
        report.update(status='FAIL',error=redact(str(error),args.serial))
        raise
    finally:
        for path in sorted(out.rglob('*')):
            if path.is_file() and path!=summary and path.suffix in ('.json','.jsonl','.log'):
                report['files'][path.relative_to(root).as_posix()]=digest(path)
        save(summary,report)
    print(report['status'],redact(str(summary),args.serial))
    return 3 if report['status']=='BLOCKED' else 0


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--identify',action='store_true')
    parser.add_argument('--budgets',type=Path)
    parser.add_argument('--out',type=Path,default=Path('out/same-build'))
    args=parser.parse_args()
    if not args.serial:
        parser.error('empty device serial')
    try:
        raise SystemExit(run(args))
    except Exception as error:
        print(redact(str(error),args.serial),file=sys.stderr)
        raise SystemExit(1) from None
