"""Collect paired SceneActivity runs from a dedicated Android lab device."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
import uuid
import zipfile
from tools.verification import digest

APP='org.animlab'
APK=Path('adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk')


def parse_csv(raw,token,reuse):
    header,*lines=raw.decode('utf8').splitlines()
    tag,variant,egl,hz,end_hz,thermal,warmup,driver=header.split(',',7)
    if tag!=token or variant!=str(reuse).lower() or len(lines)<3:
        raise ValueError('incorrect capture token, variant or frame count')
    rows=[list(map(int,line.split(','))) for line in lines]
    frames=[]
    for prev,row in zip(rows,rows[1:]):
        start,anim,constraint,upload,payload,pss,tick,frame_id,finish,present=row
        interval=present-prev[9] if prev[9]>0 and present>prev[9] else None
        frames.append(dict(startNs=start,completeNs=finish,presentNs=present,frameId=frame_id,tick=tick,
            atUs=str(present//1000) if present>0 else None,
            animationMs=anim/1e6,constraintMs=constraint/1e6,decodeMs=0,uploadMs=upload/1e6,
            uploadBytes=payload,bytes=pss,gpuMs=None,frameMs=(finish-start)/1e6 if finish>=start else None,
            presentMs=interval/1e6 if interval else None))
    return dict(token=token,group='experiment' if reuse else 'baseline',thermalStatus=int(thermal),
                throttled=None if int(thermal)<0 else int(thermal)>0,egl=egl=='true',driver=driver,
                refreshHz=float(hz),endRefreshHz=float(end_hz),warmupSeconds=int(warmup)/1e9,
                frames=frames,firstRow=rows[0],rawHash=hashlib.sha256(raw).hexdigest())


def device_info(serial,shell):
    def prop(key):
        return shell('getprop',key)
    apk=shell('pm','path',APP).removeprefix('package:')
    if not re.fullmatch(r'/data/app/[a-zA-Z0-9~+_./=-]+/base.apk',apk) or shell('sha256sum',apk).split()[0]!=digest(APK):
        raise ValueError('install the matching AnimationLab-debug.apk first')
    hw=prop('ro.hardware')
    model=prop('ro.product.model')
    virtual=(serial.startswith('emulator-') or prop('ro.boot.qemu')=='1' or prop('ro.kernel.qemu')=='1'
             or hw in ('ranchu','goldfish') or 'sdk_gphone' in model.lower())
    device=model+'-'+hashlib.sha256(serial.encode()).hexdigest()[:12]
    return dict(device=device,soc=prop('ro.soc.model') or hw,os=prop('ro.build.fingerprint'),
                build=digest(APK),physical=not virtual)


def collect(args):
    from tools.benchmark import stats
    if not (1<=args.seconds<=120 and 1<=args.warmup<=60 and 1<=args.runs<=10 and args.budget_bytes>0):
        raise ValueError('duration 1..120, warmup 1..60, pairs 1..10, positive PSS budget required')
    adb=['adb','-s',args.serial]
    def shell(*cmd):
        return subprocess.check_output(adb+['shell',*cmd],text=True,timeout=20).strip()
    def battery():
        info=shell('dumpsys','battery')
        temp=re.search(r'temperature:\s*(-?\d+)',info)
        return (int(temp[1])/10 if temp else None,
                [k for k in re.findall(r'(\w+) powered: true',info)])
    info=device_info(args.serial,shell)
    with zipfile.ZipFile(APK) as package:
        assets=hashlib.sha256(b''.join(package.read('assets/'+n) for n in
            ('lamb.json','sky.png','stars.txt','stars.png'))).hexdigest()
    power=shell('settings','get','global','low_power')
    data=dict(**info,case='D',seed=42,assetHash=assets,
              power='low_power='+power,budgetBytes=args.budget_bytes,warmupSeconds=args.warmup,
              load=dict(bones2d=20,bones3d=64,vertices=10000,backgroundFps=30),runs=[],
              clock='EGL_ANDROID_get_frame_timestamps',memory='process PSS sampled every 500 ms',
              decode='preloaded atlas',experiment='reuse unchanged 2D batch')
    out=args.out
    out.parent.mkdir(exist_ok=True,parents=True)
    raw_dir=out.parent/(out.stem+'-raw')
    if out.exists() or raw_dir.exists():
        raise ValueError('choose a new capture path to retain previous runs')
    raw_dir.mkdir()
    for i in range(2*args.runs):
        # Public run identifier shared by the CSV filename and its header.
        run_id='bench'+uuid.uuid4().hex[:16]
        remote='files/'+run_id+'.csv'
        before,charging=battery()
        reuse=bool(i%2)
        shell('am','start','-S','-W','-n',APP+'/.SceneActivity','--es','capture',run_id,
              '--ez','reuse',str(reuse).lower(),'--ei','duration',str(args.seconds),'--ei','warmup',str(args.warmup))
        deadline=time.monotonic()+args.seconds+args.warmup+15
        time.sleep(args.warmup+args.seconds)
        while True:
            result=subprocess.run(adb+['exec-out','run-as',APP,'cat',remote],capture_output=True,timeout=15)
            if result.stdout.startswith(run_id.encode()+b','):
                break
            if time.monotonic()>=deadline:
                raise ValueError('capture interrupted or unavailable, inspect AnimCapture and app lifecycle')
            time.sleep(.5)
        raw=result.stdout
        (raw_dir/(run_id+'.csv')).write_bytes(raw)
        run=parse_csv(raw,run_id,reuse)
        shell('am','force-stop',APP)
        after,end_charging=battery()
        run.update(temperatureC=after,startTemperatureC=before,charging=charging,endCharging=end_charging,
                   power='low_power='+shell('settings','get','global','low_power'))
        data.setdefault('refreshHz',run['refreshHz'])
        data.setdefault('driver',run['driver'])
        data['runs'].append(run)
        frames=run['frames']
        sample=dict(group=run['group'],samples=len(frames),displayed=sum(s['presentMs'] is not None for s in frames),
                    animationMs=stats([s['animationMs'] for s in frames]),uploadBytes=sum(s['uploadBytes'] for s in frames))
        print(json.dumps(sample),flush=True)
        (raw_dir/'progress.json').write_text(json.dumps(data,allow_nan=False),'utf8')
    (raw_dir/'progress.json').rename(out)
    print('capture saved',out,'physical',data['physical'])
    return 0
