"""Check touch response with no sensor permissions on a dedicated portrait device."""
import argparse
import io
import json
from pathlib import Path
import re
import subprocess
import time

import numpy as np
from PIL import Image
from tools.capture import APP, device_info
from tools.verification import digest


def run(serial,out):
    adb=['adb','-s',serial]
    def shell(*cmd):
        return subprocess.check_output(adb+['shell',*cmd],text=True,timeout=30).strip()
    def foreground():
        if not shell("dumpsys window displays | grep 'mCurrentFocus.*org.animlab/.*MainActivity'"):
            raise RuntimeError('keep Animation Lab in the foreground')
    initial=device_info(serial,shell)
    info=initial.copy()
    package=shell('dumpsys','package',APP)
    if 'Package [org.animlab]' not in package or re.search(
            r'android.permission.(BODY_SENSORS|HIGH_SAMPLING_RATE_SENSORS|ACTIVITY_RECOGNITION)',package):
        raise ValueError('expected lab package without sensor permissions')
    out.mkdir(parents=True,exist_ok=False)
    shell('am','start','-W','-S','-n',APP+'/.MainActivity')
    time.sleep(2)
    w,h=map(int,re.findall(r'(\d+)x(\d+)',shell('wm','size'))[-1])
    if h<=w:
        raise ValueError('portrait display required')
    info.update(scope='touch-without-sensor-permissions',size=[w,h],samples={},images={})
    centers=[]
    for label,end in [('up',.12),('down',.88),('upAgain',.12)]:
        foreground()
        shell('input','swipe',str(w//2),str(h//2),str(w//2),str(round(h*end)),'450')
        # Cover a whole period of the idle sinusoid (2*pi/2.2 seconds).
        start=time.monotonic()
        rows=[]
        while len(rows)<6 or time.monotonic()-start<3.2:
            foreground()
            raw=subprocess.check_output(adb+['exec-out','screencap','-p'],timeout=20)
            image=Image.open(io.BytesIO(raw))
            if image.size!=(w,h):
                raise ValueError('display size changed')
            # Only retain the central canvas. Exclude system bars and labels.
            crop=image.crop((0,h//2-w//3,w,h//2+w//3)).convert('RGB')
            band=np.asarray(crop)[:,int(w*.78):int(w*.85),2]
            y=np.nonzero(band>110)[0]
            if len(y)<w:
                raise RuntimeError('ribbon not detected')
            rows.append(float((y.mean()-crop.height/2)/w))
            if len(rows)==1:
                path=out/(label+'.png')
                crop.save(path)
                info['images'][path.name]=digest(path)
            time.sleep(.12)
        info['samples'][label]=rows
        centers.append((max(rows)+min(rows))/2)
    shell('am','force-stop',APP)
    if device_info(serial,shell)!=initial:
        raise RuntimeError('device or APK changed')
    info['shiftWidths']=min(centers[1]-centers[0],centers[1]-centers[2])
    info['status']='FAIL' if info['shiftWidths']<.10 else 'PASS' if info['physical'] else 'BLOCKED'
    (out/'report.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n','utf8')
    print(info['status'],'centers',centers,'minimum shift',info['shiftWidths'])
    return {'PASS':0,'FAIL':1,'BLOCKED':3}[info['status']]


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    raise SystemExit(run(args.serial,args.out))
