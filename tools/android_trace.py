"""Bind raw Android samples to native-size frames and prepare independent GPU comparisons."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile

import numpy as np
from PIL import Image

from tools.android_pixels import regions
from tools.capture import APK
from tools.notices import check_apk
from tools.scene_art import SIZES
from tools.verification import digest


def comet(package,case,row):
    # Locate the opaque white core in the selected input, even if hidden by the actor.
    x,y,w,h,*offset=row['cometRect']
    if case=='A':
        image=Image.open(io.BytesIO(package.read('assets/frames/%d.png'%row['frame'])))
    else:
        u,v=offset
        image=package.crop((u,v,u+w,v+h))
    if image.size!=(w,h):
        raise ValueError('incorrect comet dimensions')
    j,i=np.where((np.asarray(image.convert('RGBA'))==255).all(axis=2))
    if not len(i):
        raise ValueError('missing comet core')
    return [x+i.mean()+.5,y+j.mean()+.5]


def prepare(source,out):
    report=json.loads((source/'report.json').read_text('utf8'))
    if report['quick'] or report['scope']!='pixels' or set(report['results'])!=set('ABCD'):
        raise ValueError('complete four-case capture required')
    apk=check_apk(APK)
    if apk['apk']!=report['build']:
        raise ValueError('capture APK changed')
    locks=json.loads(Path('sources/assets.json').read_text('utf8'))
    def locked(path):
        raw=path.read_bytes()
        if path.suffix!='.png':
            raw=raw.replace(b'\r\n',b'\n')
        sha=hashlib.sha256(raw).hexdigest()
        if sha!=locks[path.as_posix()]:
            raise ValueError('unfrozen input '+str(path))
        return sha
    tags=locked(Path('cases/lamb.json'))+locked(Path('tools/scene_art.py'))
    asset=hashlib.sha256(tags.encode()).hexdigest()
    layout=Path('fixtures/input-A/layout.json')
    locked(layout)
    boxes=json.loads(layout.read_text('utf8'))['boxes']
    out.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(APK) as package:
        stars=Image.open(io.BytesIO(package.read('assets/stars.png')))
        for case in 'ABCD':
            actual=source/case
            original=Path('fixtures/golden',case)
            trace=original/'trace.json'
            locked(trace)
            gold=json.loads(trace.read_text('utf8'))
            result=report['results'][case]
            if digest(trace)!=result['trace'] or list(SIZES[case])!=result['size']:
                raise ValueError('changed reference or dimensions '+case)
            rows=list(map(json.loads,(actual/'device.jsonl').read_text('utf8').splitlines()))
            samples=result['samples']
            if len(gold['frames'])!=len(rows) or len(rows)!=len(samples):
                raise ValueError('missing frames '+case)
            marker=rows[0]['token']+' done '+str(len(rows)-1)+' %dx%d'%SIZES[case]
            if marker not in (actual/'capture.log').read_text('utf8').splitlines():
                raise ValueError('capture identity mismatch '+case)
            ref=out/case
            ref.mkdir()
            for n,(row,expected,pair) in enumerate(zip(rows,gold['frames'],samples)):
                if row['tick']!=n or pair['tick']!=n or row['token']!=rows[0]['token']:
                    raise ValueError('invalid sequence '+case)
                row['image']=f'{n:04}.png'
                src=original/expected['image']
                if digest(actual/row['image'])!=pair['actual'] or locked(src)!=pair['reference']:
                    raise ValueError('frame changed '+case+str(n))
                if not (ref/src.name).exists():
                    shutil.copyfile(src,ref/src.name)
                expected['rois']=regions(case,expected,boxes)
                if case in 'AD':
                    row.setdefault('keypoints',{})['comet']=comet(package if case=='A' else stars,case,row)
            # Only the comparison policy and regions differ from the frozen CPU oracle.
            gold['meta'].update(path='gpu',sourceTrace=locked(trace))
            (ref/'trace.json').write_text(json.dumps(gold,allow_nan=False)+'\n','utf8')
            meta={k:report[k] for k in ('device','physical','build','os','soc')}
            meta.update(case=case,seedId='42',camera='ortho',path='gpu',colorSpace='sRGB',
                        alpha='straight',size=SIZES[case],assetHash=asset,rawHash=digest(actual/'device.jsonl'))
            (actual/'trace.json').write_text(json.dumps(dict(meta=meta,frames=rows),allow_nan=False)+'\n','utf8')
            print(case,len(rows),'samples',sum(len(r['events']) for r in rows),'events',
                  sorted(set(r['generation'] for r in rows)),'generations')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--actual',type=Path,required=True)
    parser.add_argument('--reference',type=Path,required=True)
    args=parser.parse_args()
    prepare(args.actual,args.reference)
