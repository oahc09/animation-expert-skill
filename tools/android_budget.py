"""Exercise real GLES fallback paths and deterministic frame-budget signals."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import tarfile
import time

from PIL import Image
from tools.android_pixels import readback
from tools.capture import APP,device_info


def require(ok,detail):
    if not ok:
        raise RuntimeError(detail)


def run(serial,out):
    adb=['adb','-s',serial]
    def shell(*cmd):
        return subprocess.check_output(adb+['shell',*cmd],timeout=30,text=True).strip()
    report=device_info(serial,shell)
    out.mkdir(parents=True,exist_ok=False)
    report.update(scope='injected-limits',capacity=[],signalsNs=[25000000,15000000])
    for slots,route in [(3,3),(0,2),(4,0)]:
        shell('am','start','-S','-W','-n',APP+'/.MainActivity','--ei','paletteSlots',str(slots))
        pid=shell('pidof',APP)
        require(pid.isdecimal(),'missing app process')
        def wait(marker):
            deadline=time.monotonic()+20
            while time.monotonic()<deadline:
                log=subprocess.check_output(adb+['logcat','-d','--pid='+pid,'-v','raw','-s','AnimLab:I',
                    'AndroidRuntime:E'],timeout=10,encoding='utf8',errors='replace')
                (out/f'capacity-{slots}.log').write_text(log,'utf8')
                require(not re.search('FATAL|FAILED|failed|Exception',log),log[-600:])
                if marker in log:
                    return log
                time.sleep(.2)
            raise RuntimeError('missing '+marker)
        wait('draw generation=')
        shell('input','keyevent','KEYCODE_HOME')
        log=wait('glObjects=0')
        require(f'path={route} available={slots} forced={slots} ' in log,'wrong active palette')
        samples=re.findall(r'capacity test=\d+ slots=(\d+) route=(\d+) samples=100 vertices=130 error=(\S+)',log)
        require([(int(s),int(r)) for s,r,_ in samples]==[(4,0),(3,1),(3,3),(1,3),(0,2),(4,0)],'capacity coverage')
        errors=list(float(e) for _,_,e in samples)
        require(all(math.isfinite(e) and 0<=e<=1e-4 for e in errors),'vertex error')
        report['capacity'].append(dict(slots=slots,route=route,worstM=max(errors),remaining=0))
        print('slots',slots,'route',route,'worst m',max(errors),'released',flush=True)

    start,end=63,103
    frames=[]
    for injected in (False,True):
        folder=out/('injected' if injected else 'control')
        folder.mkdir()
        names,raw=readback(adb,shell,folder,'D',start,end,768,960,'--ez','budgetTest',str(injected).lower())
        rows=list(map(json.loads,(folder/'device.jsonl').read_text().splitlines()))
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
            require(archive.getnames()==names,'missing pixels')
            for name,row in zip(names,rows):
                with Image.open(archive.extractfile(name)) as src:
                    image=src.transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert('RGB')
                row.pop('token')
                row['rgb']=hashlib.sha256(image.tobytes()).hexdigest()
                if row['tick'] in (69,82,99):
                    image.save(folder/('%d.png'%row['tick']))
        frames.append(rows)
    gold=json.loads(Path('fixtures/golden/D/trace.json').read_text('utf8'))['frames']
    changes=[0,0,0]
    events=[]
    reduced=0
    for a,b in zip(*frames):
        i=b['tick']
        level=0 if i<68 or i>=98 else 1 if i<74 or i>=86 else 2
        require(a['budgetLevel']==0 and b['budgetLevel']==level,'level '+str(i))
        require(a['events']==b['events']==gold[i]['events'],'events '+str(i))
        events.extend(b['events'])
        require(a['visualFrame']==a['frame'] and b['visualFrame']==b['frame']//(2 if level else 1)*(2 if level else 1),
                'background cadence '+str(i))
        require(b['particlesDrawn']==(a['particlesDrawn']//2 if level==2 else a['particlesDrawn']),'particles '+str(i))
        reduced+=b['particlesDrawn']<a['particlesDrawn']
        changes[level]+=a['rgb']!=b['rgb']
        for key in ('rgb','budgetLevel','visualFrame','particlesDrawn','cometRect'):
            a.pop(key)
            b.pop(key)
        require(a==b,'changed logical pose '+str(i))
    require(changes[0]==0 and min(changes[1:])>0 and reduced>0 and events,'missing degradation or restoration')
    require(device_info(serial,shell)['build']==report['build'],'changed build')
    report.update(samples=end-start+1,changedByLevel=changes,reducedParticleFrames=reduced,events=events,
                  status='PASS' if report['physical'] else 'BLOCKED')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print('D changed by level',changes,'particle frames reduced',reduced,'events',events)
    print(report['status'],'physical',report['physical'])
    return 0 if report['physical'] else 3


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    raise SystemExit(run(args.serial,args.out))
