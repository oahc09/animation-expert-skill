"""Paired device experiments. Never replace the packaged source or frozen references."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

from PIL import Image
from tools.android_pixels import readback
from tools.capture import device_info
from tools.scene_art import SIZES


def run(serial,out):
    adb=['adb','-s',serial]
    def shell(*cmd):
        return subprocess.check_output(adb+['shell',*cmd],timeout=25,text=True).strip()
    info=device_info(serial,shell)
    out.mkdir(parents=True,exist_ok=False)
    info.update(scope='asset-recovery',results=[],issues=[])
    for case,tick,rolling in [('A',36,False),('A',36,True),('A',48,False),('B',0,False)]:
        label=case+str(tick)+('-rolling' if rolling else '')
        start=max(0,tick-1)
        end=tick+1
        w,h=SIZES[case]
        pairs=[]
        for fail in (False,True):
            folder=out/(label+('-fault' if fail else '-control'))
            folder.mkdir()
            options=['--ez','rolling',str(rolling).lower()]
            if fail:
                options+=['--ei','faultTick',str(tick)]
            names,raw=readback(adb,shell,folder,case,start,end,w,h,*options)
            rows={}
            records=list(map(json.loads,(folder/'device.jsonl').read_text().splitlines()))
            with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
                if archive.getnames()!=names:
                    raise RuntimeError('incomplete readback')
                for name,row in zip(names,records):
                    i=row['tick']
                    with Image.open(archive.extractfile(name)) as src:
                        image=src.transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert('RGB')
                    row.pop('token')
                    row['rgb']=hashlib.sha256(image.tobytes()).hexdigest()
                    rows[i]=row
                    if fail and i==tick:
                        image.save(folder/'fallback.png')
                        marker=image.getpixel((w//2,h//2-2))
                        background=image.getpixel((0,0))
            pairs.append(rows)
        control,actual=pairs
        failed=actual[tick]
        action='last-valid' if tick==36 else 'placeholder'
        checks=dict(cleanControl=all('failure' not in r for r in control.values()),
                    action=failed.get('action')==action,
                    reason=('rig.version=99' if case=='B' else 'decode failed') in failed.get('failure',''),
                    generation=failed['generation']==control[tick]['generation']==(2 if tick==48 else 1),
                    isolated=failed['rgb']!=control[tick]['rgb'],
                    otherFrames=all(row==control[i] for i,row in actual.items() if i!=tick))
        if action=='last-valid':
            checks['previous']=all(failed[k]==actual[tick-1][k] for k in ('rgb','frame','generation'))
        else:
            checks['marker']=failed['frame']==-1 and marker[0]>240 and marker[1]>110 and max(background)<60
        if tick==48:
            checks['newGeneration']=failed['generation']==actual[tick-1]['generation']+1 and failed['rgb']!=actual[tick-1]['rgb']
        info['results'].append(dict(name=label,checks=checks,fault=failed,restored=actual[end]['rgb'],
                                    control=control[end]['rgb']))
        errors=[k for k,v in checks.items() if not v]
        if errors:
            info['issues'].append([label,errors])
        print(label,errors or 'OK',failed.get('action'),failed.get('failure'),flush=True)
    if device_info(serial,shell)['build']!=info['build']:
        raise RuntimeError('APK changed during experiment')
    info['status']='FAIL' if info['issues'] else 'PASS' if info['physical'] else 'BLOCKED'
    (out/'report.json').write_text(json.dumps(info,indent=2)+'\n','utf8')
    print(info['status'],'physical',info['physical'])
    return {'PASS':0,'FAIL':1,'BLOCKED':3}[info['status']]


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    raise SystemExit(run(args.serial,args.out))
