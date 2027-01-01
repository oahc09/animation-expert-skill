"""Off-screen lab player. No output from here is promoted to an independent golden."""
from collections import OrderedDict
import hashlib
import os
import numpy as np
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

from PIL import Image
from tools.routing import ROOT
from tools.scene_art import SIZES, landscape, comet, lamb, robots, crystal


def checksum(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def executable():
    for rel in ('out/cpu/Release/case_replay.exe','out/cpu/case_replay','out/cpu/Release/case_replay'):
        if (ROOT/rel).is_file():
            return ROOT/rel
    raise FileNotFoundError('build case_replay with python animctl build --target cpu')


def simulate(case,seed,disabled='none'):
    args=[str(executable()),case,str(seed),'cases/lamb.json',disabled]
    return json.loads(subprocess.check_output(args,cwd=ROOT))


def sequence(directory,size):
    directory.mkdir(exist_ok=True)
    regions={}
    for i in range(60):
        foreground,center=comet(size,i)
        rect=foreground.getbbox()
        path=directory/f'{i:02d}.png'
        foreground.save(path,compress_level=1)
        regions[i]=(path,rect,center)
    return regions


def render(case,seed,dest,trace=None,disabled='none'):
    if not 0<=seed<=4294967295:
        raise ValueError('seed must be uint32')
    if disabled!='none' and case!=('D' if disabled=='crystal' else 'C'):
        raise ValueError('C supports ik/root/compression, D supports crystal')
    dest=dest.resolve()
    golden=(ROOT/'fixtures/golden').resolve()
    if dest.is_relative_to(golden) or (trace and trace.resolve().is_relative_to(golden)):
        raise ValueError('reference directory is read-only during replay')
    dest.mkdir(parents=True,exist_ok=True)
    size=SIZES[case]
    background=landscape(case,seed)
    frames=simulate(case,seed,disabled)
    inputs=[ROOT/'cases/lamb.json',ROOT/'tools/scene_art.py']
    meta=dict(device=platform.platform(),build=checksum(executable()),physical=False,
              seedId=str(seed),assetHash=hashlib.sha256(''.join(map(checksum,inputs)).encode()).hexdigest(),
              camera='ortho',colorSpace='sRGB',alpha='straight',path='cpu',
              case=case,size=size,disabled=disabled,command=sys.argv,version='1.0.0')
    cache=OrderedDict()
    if case=='A':
        regions=sequence(dest/'foreground',size)
        background.save(dest/'background.png')
        bytes_per_frame=4*size[0]*size[1]
        ledger=dict(fullResidentBytes=bytes_per_frame*60,rollingPeakBytes=0,
                    layeredPeakBytes=0,rollingPayloadBytes=0,layeredPayloadBytes=0,loads=0)
        meta['pixelLedger']=ledger
    generation=0
    rendered={}
    for n,f in enumerate(frames):
        if f['generation']!=generation:
            generation=f['generation']
            cache.clear()
        index=f['frame']
        if case=='A':
            path,rect,center=regions[index]
            if index not in cache:
                start=time.perf_counter_ns()
                if len(cache)==3:
                    cache.popitem(last=False)
                with Image.open(path) as src:
                    cache[index]=src.convert('RGBA')
                ledger['loads']+=1
                ledger['rollingPeakBytes']=max(ledger['rollingPeakBytes'],len(cache)*bytes_per_frame)
                ledger['rollingPayloadBytes']+=bytes_per_frame
                patch=cache[index].crop(rect)
                payload=4*patch.width*patch.height
                ledger['layeredPeakBytes']=max(ledger['layeredPeakBytes'],bytes_per_frame+payload)
                ledger['layeredPayloadBytes']+=payload
                if 'seek' in f['events']:
                    ledger['seekDecodeMs']=(time.perf_counter_ns()-start)/1e6
            else:
                cache.move_to_end(index)
            f['keypoints']={'comet':center}
            f['rois']={'edge':[rect[0],rect[1],rect[2]-rect[0],rect[3]-rect[1]]}
            fg=cache[index]
            im=background.copy()
            im.paste(fg,(0,0),fg)
            # Compare only the dirty rectangle, keeping the rest of the background untouched.
            sub=np.asarray(background.crop(rect),dtype=np.uint32)
            patch=fg.crop(rect)
            rgba=np.asarray(patch,dtype=np.uint32)
            alpha=rgba[:,:,3:]
            expected=(rgba[:,:,:3]*alpha+sub*(255-alpha)+127)//255
            if not np.array_equal(expected,np.asarray(im.crop(rect))):
                raise ValueError(f'layer mismatch frame {index}')
        else:
            im=background.copy()
            if case=='D':
                fg,center=comet(size,index)
                im.paste(fg,(0,0),fg)
            if case in 'BD':
                lamb(im,f)
                f['rois']={'edge':[135,235,500,540],'occlusion':[235,465,310,138]}
            if case=='D':
                if 'crystal' in f['joints']:
                    crystal(im,f)
                f['keypoints']['comet']=center
            if case=='C':
                robots(im,f)
                f['rois']={'standard':[40,85,505,625],'long':[625,40,555,670]}
        f['image']=f'{n:04d}.png'
        im.save(dest/f['image'],compress_level=1)
        rendered[index]=f['image']
    if case=='A':
        ledger['layeredPayloadBytes']+=bytes_per_frame*generation
        ledger['fullFramesCompared']=len(rendered)
    report={'meta':meta,'frames':frames}
    payload=json.dumps(report,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
    (dest/'trace.json').write_text(payload,'utf8')
    if trace and trace.resolve()!=dest/'trace.json':
        trace.parent.mkdir(exist_ok=True,parents=True)
        for f in frames:
            f['image']=os.path.relpath(dest/f['image'],trace.parent)
        trace.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False)+'\n','utf8')
    print(f'{case}: {len(frames)} samples, {dest / "trace.json"}',flush=True)
    return 0
