"""Offline A oracle. Reads only uncomposited artwork, never a playback trace."""
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image

INPUT=Path('fixtures/input-A')
LAYOUT='73b2334feb416dd146ee41b478eef03981e1e5d803128eb5e7fd0eeafe940d6c'


def sequence():
    # Inclusive 3.2 s checkpoint. Index segments derive directly from the storyboard.
    indices=[*range(24),*range(24,12,-1),*range(48,60),*range(49)]
    for i,index in enumerate(indices):
        backwards=24<=i<36
        ts=Fraction(i,30)*1000000
        at=math.floor(ts) if backwards else math.ceil(ts)
        phase=i if i<24 else 48-i if backwards else 48+(i-36)
        logical=math.ceil(Fraction(phase,30)*1000000)
        angle=math.radians(6*index)
        center=[round(632+442.4*math.cos(angle)),round(812+336*math.sin(angle))]
        event={24:'reverse',36:'seek',48:'surface'}.get(i)
        yield dict(atUs=str(at),logicalUs=str(logical),frame=index,generation=1+int(i>=48),
                   dispose='keep',mask=[],events=[event] if event else [],joints={},
                   keypoints={'comet':center},image=f'{index:02}.png')


def build(out):
    layout=(INPUT/'layout.json').read_bytes().replace(b'\r\n',b'\n')
    if hashlib.sha256(layout).hexdigest()!=LAYOUT:
        raise ValueError('A source layout has changed')
    doc=json.loads(layout)
    for name,key in [('sky.png','sky'),('comets.png','atlas')]:
        if hashlib.sha256((INPUT/name).read_bytes()).hexdigest()!=doc[key]:
            raise ValueError('A source pixels have changed')
    out.mkdir(parents=True,exist_ok=False)
    with Image.open(INPUT/'sky.png') as sky,Image.open(INPUT/'comets.png') as atlas:
        for i,(x,y,w,h,u,v) in enumerate(doc['boxes']):
            fg=np.array(atlas.crop((u,v,u+w,v+h)),dtype=np.float64)
            bg=np.array(sky.crop((x,y,x+w,y+h)),dtype=np.float64)
            opacity=fg[:,:,3:]/255.
            rgb=np.rint(bg+opacity*(fg[:,:,:3]-bg)).astype(np.uint8)
            canvas=sky.copy()
            canvas.paste(Image.fromarray(rgb),(x,y))
            canvas.save(out/f'{i:02}.png')
    meta=dict(case='A',seedId='42',path='cpu',colorSpace='sRGB',alpha='straight',camera='ortho',
              assetHash=doc['assetHash'],layoutHash=LAYOUT,size=[1264,2800],oracle='analytic-A-v1')
    (out/'trace.json').write_text(json.dumps(dict(meta=meta,frames=list(sequence())),indent=2)+'\n','utf8')
    print('A reference built',out)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    build(parser.parse_args().out)
