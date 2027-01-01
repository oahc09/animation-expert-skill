"""Fixed-checkpoint Android recovery. Use a dedicated, unlocked device."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time
from tools.capture import APP,device_info
from tools.verification import digest

TICKS={'A':36,'A-rolling':36,'B':75,'C':60,'D':75}


def collect(args):
    adb=['adb','-s',args.serial]
    def shell(*cmd):
        return subprocess.check_output(adb+['shell',*cmd],timeout=30,text=True).strip()
    report=device_info(args.serial,shell)
    budgets={}
    if args.budgets:
        raw=args.budgets.read_bytes()
        spec=json.loads(raw)
        budgets=spec['pssBytes']
        if (spec['device']!=report['device'] or set(budgets)!=set(TICKS) or
                not all(type(n) is int and n>0 for n in budgets.values())):
            raise ValueError('expected matching device and positive PSS byte budgets for '+str(list(TICKS)))
        report['budgetHash']=hashlib.sha256(raw).hexdigest()
    report.update(scope='fixed-checkpoint-recovery',pssBytes=budgets,results={},issues=[],blocked=[])
    if not report['physical']:
        report['blocked'].append('emulator')
    if not budgets:
        report['blocked'].append('no pre-registered budgets')
    print(report['device'],report['build'],flush=True)
    args.out.mkdir(parents=True,exist_ok=False)
    activity=APP+'/.SceneActivity'
    for name,tick in TICKS.items():
        shell('am','start','-S','-W','-n',activity,'--es','scene',name[0],'--ei','tick',str(tick),
              '--ez','resources','true','--ez','rolling',str(name=='A-rolling').lower())
        pid=shell('pidof',APP)
        if not pid.isdecimal():
            raise RuntimeError('scene failed to start '+name)
        path=args.out/(name+'.log')
        def wait(pattern):
            deadline=time.monotonic()+18
            while time.monotonic()<deadline:
                log=subprocess.check_output(adb+['logcat','--pid='+pid,'-d','-v','raw','-s',
                    'AnimResources:I','AnimScene:I','AndroidRuntime:E'],timeout=10,encoding='utf8',errors='replace')
                path.write_text(log,'utf8')
                if 'FATAL EXCEPTION' in log:
                    break
                if pattern in log:
                    return log.splitlines()
                time.sleep(.2)
            raise RuntimeError(name+' missing '+pattern+' see '+str(path))
        wait('draw generation=1 tick='+str(tick)+' ')
        shell('am','send-trim-memory',APP,'RUNNING_LOW')
        wait('draw generation=2 tick='+str(tick)+' ')
        shell('input','keyevent','KEYCODE_HOME')
        wait('release gen=2 ')
        shell('am','start','--activity-single-top','-W','-n',activity)
        wait('draw generation=3 tick='+str(tick)+' ')
        shell('input','keyevent','KEYCODE_HOME')
        lines=wait('release gen=3 ')
        rows=[]
        events=[]
        for line in lines:
            if line.startswith(('draw gen=','release gen=')):
                fields=dict(v.split('=',1) for v in line.split()[1:])
                rows.append(dict(op=line.split()[0],**{k:int(v) if v.isdecimal() else v for k,v in fields.items()}))
            if ' events=' in line and ' events=null ' not in line:
                events.append(line)
        peak=max(r['pss'] for r in rows)
        report['results'][name]=dict(samples=rows,events=events,sampledPssMax=peak,logHash=digest(path))
        issues=report['issues']
        if [(r['op'],r['gen']) for r in rows]!=[(op,i) for i in range(1,4) for op in ('draw','release')]:
            issues.append(name+' generation sequence')
        if any(r['error'] or r['pss']<=0 for r in rows):
            issues.append(name+' invalid GL or memory reading')
        released=[r for r in rows if r['op']=='release']
        if [r['cause'] for r in released]!=['trim10','pause','pause'] or any(r['remaining'] for r in released):
            issues.append(name+' release failure')
        draws=[r for r in rows if r['op']=='draw']
        if (len({(r['w'],r['h'],r['crc']) for r in draws})!=1 or
                any(r['tick']!=tick or min(r['textures'],r['decodePeak'],r['uploadPeak'])<=0 for r in draws)):
            issues.append(name+' inconsistent draw')
        if name in ('B','D') and (not events or any(not e.endswith(' generation=1') for e in events)):
            issues.append(name+' absent or redelivered events')
        if budgets and peak>budgets[name]:
            issues.append(name+' PSS over budget')
        print(name,'PSS',peak,'textures',rows[0].get('textures'),'crc',rows[0].get('crc'),flush=True)
    a,b=(report['results'][n]['samples'][0] for n in ('A','A-rolling'))
    if a.get('crc')!=b.get('crc') or b.get('textures')!=4*1264*2800*4:
        report['issues'].append('A layout mismatch or incomplete rolling cache')
    report['status']='FAIL' if report['issues'] else 'BLOCKED' if report['blocked'] else 'PASS'
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report['status'],report['issues'],report['blocked'])
    return {'PASS':0,'FAIL':1,'BLOCKED':3}[report['status']]


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--budgets',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    raise SystemExit(collect(parser.parse_args()))
