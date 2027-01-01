"""Native GLES pixel comparisons. This diagnostic does not verify motion or timing."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import secrets
import subprocess
import tarfile
import time

import numpy as np
from PIL import Image,ImageChops
from tools.capture import APP,device_info
from tools.verification import digest

CHECK={'A':36,'B':75,'C':60,'D':75}


def regions(case,row,boxes):
    if case=='A':
        return {'edge':boxes[row['frame']][:4]}
    if case=='C':
        return {'standard':[40,85,505,625],'long':[625,40,555,670]}
    result={'edge':[135,235,500,540],'occlusion':[235,465,310,138]}
    if case=='D':
        x,y=row['keypoints']['crystal']
        left,top=int(x)-90,int(y)-90
        result['crystal']=[left,top,min(180,768-left),min(180,960-top)]
    return result


def readback(adb,shell,folder,case,start,end,w,h,*options):
    token=secrets.token_hex(8)
    shell('am','start','-S','-W','-n',APP+'/.SceneActivity','--es','scene',case,'--ei','tick',str(start),
          '--ei','end',str(end),'--es','pixels',token,*options)
    pid=shell('pidof',APP)
    deadline=time.monotonic()+30+2*(end-start)
    while True:
        log=subprocess.check_output(adb+['logcat','-d','--pid='+pid,'-v','raw','-s','AnimPixels:I',
            'AnimScene:I','AndroidRuntime:E'],timeout=15,encoding='utf8',errors='replace')
        (folder/'capture.log').write_text(log,'utf8')
        if f'{token} done {end} {w}x{h}' in log:
            break
        if 'FATAL EXCEPTION' in log or time.monotonic()>deadline:
            raise RuntimeError(case+' readback failed '+log[-600:])
        time.sleep(.4)
    records=subprocess.check_output(adb+['exec-out','run-as',APP,'cat',f'cache/gpu-{case}/trace.jsonl'],timeout=30)
    (folder/'device.jsonl').write_bytes(records)
    keys=[(r['token'],r['tick']) for r in map(json.loads,records.splitlines())]
    if keys!=[(token,i) for i in range(start,end+1)]:
        raise ValueError('stale or incomplete device trace '+case)
    names=[f'cache/gpu-{case}/{i}.png' for i in range(start,end+1)]
    raw=subprocess.check_output(adb+['exec-out','run-as',APP,'tar','-cf','-',*names],timeout=120)
    return names,raw


def capture(serial,out,cases,quick):
    adb=['adb','-s',serial]
    def shell(*cmd):
        return subprocess.check_output(adb+['shell',*cmd],timeout=25,text=True).strip()
    report=device_info(serial,shell)
    report.update(scope='pixels',quick=quick,results={},status='PASS' if report['physical'] else 'BLOCKED')
    out.mkdir(parents=True,exist_ok=False)
    locks=json.loads(Path('sources/assets.json').read_text('utf8'))
    def locked(path):
        content=path.read_bytes()
        if path.suffix=='.json':
            content=content.replace(b'\r\n',b'\n')
        if hashlib.sha256(content).hexdigest()!=locks[path.as_posix()]:
            raise ValueError('unfrozen input '+str(path))
        return path
    boxes=json.loads(locked(Path('fixtures/input-A/layout.json')).read_text('utf8'))['boxes']
    for case in cases:
        root=Path('fixtures/golden',case)
        trace=locked(root/'trace.json')
        doc=json.loads(trace.read_text('utf8'))
        frames=doc['frames']
        w,h=doc['meta']['size']
        start,end=(CHECK[case],CHECK[case]) if quick else (0,len(frames)-1)
        folder=out/case
        folder.mkdir()
        names,raw=readback(adb,shell,folder,case,start,end,w,h)
        data=dict(trace=digest(trace),size=[w,h],samples=[],failed=0,worst={})
        report['results'][case]=data
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
            if archive.getnames()!=names:
                raise RuntimeError('incomplete capture')
            for index,name in enumerate(names,start):
                row=frames[index]
                path=locked(root/row['image'])
                with Image.open(archive.extractfile(name)) as src,Image.open(path) as ref:
                    if src.size!=ref.size or src.size!=(w,h) or src.getextrema()[3]!=(255,255):
                        raise ValueError('expected native-size opaque composite')
                    actual=src.transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert('RGB')
                    diff=ImageChops.difference(actual,ref.convert('RGB'))
                output=folder/f'{index:04}.png'
                actual.save(output,compress_level=1)
                roi=regions(case,row,boxes)
                values={}
                for key,(x,y,r,s) in roi.items():
                    if not (0<=x<x+r<=w and 0<=y<y+s<=h):
                        raise ValueError('invalid region '+key)
                    errors=np.asarray(diff.crop((x,y,x+r,y+s))).max(axis=2)
                    fraction=float((errors<=3).mean())
                    values[key]=fraction
                    data['worst'][key]=min(data['worst'].get(key,1),fraction)
                if min(values.values())<.99:
                    data['failed']+=1
                    report['status']='FAIL'
                    diff.point(lambda x:min(255,8*x)).save(folder/f'heat-{index:04}.png',compress_level=1)
                data['samples'].append(dict(tick=index,reference=digest(path),actual=digest(output),roi=roi,within=values))
        print(case,len(data['samples']),'failed',data['failed'],data['worst'],flush=True)
        (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report['status'],'physical',report['physical'])
    return {'FAIL':1,'BLOCKED':3,'PASS':0}[report['status']]


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--cases',default='ABCD')
    parser.add_argument('--quick',action='store_true')
    args=parser.parse_args()
    if not args.cases or len(set(args.cases))!=len(args.cases) or set(args.cases)-set(CHECK):
        parser.error('expected distinct case letters A to D')
    raise SystemExit(capture(args.serial,args.out,args.cases,args.quick))
