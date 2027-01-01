"""Recreate 24 hosted CPU wardrobe captures through the native Case B player."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import math
import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageOps
from tools.replay import executable
from tools.routing import ROOT
from tools.scene_art import lamb, landscape, oval

SEASONS=('spring','summer','autumn','winter')
ROLES=('meadow','moor')
ACTIONS=('breathe','wind','tap')


def render_frame(background,row):
    # Keep the frozen v1.0.0 scene source unchanged. Restyle only pixels actually
    # painted by the original lamb, then composite accessories using the slot mask.
    im=background.copy()
    lamb(im,row)
    original=np.asarray(im)
    pixels=original.copy()
    painted=np.any(original!=np.asarray(background),axis=2)
    def rgb(s): return ImageColor.getrgb(s)
    def at_color(s): return painted & np.all(original[:,:,:3]==rgb(s),axis=2)
    role,season=row['slots'][1:3]
    colors={'scarf-spring':('#83c6a0','#357b6f'),'scarf-summer':('#4eace8','#315e99'),
            'scarf-autumn':('#e7a252','#a85a40'),'scarf-winter':('#bba6dd','#655487')}
    scarf1,scarf2=colors[season]
    mapping={'#1eac98':scarf1,'#097871':scarf2}
    if role=='wool-moor':
        mapping.update({'#d9caa6':'#80675f','#fff2cf':'#bc9278','#fff8e3':'#edc6a7','#302a39':'#342e3a'})
    for src,dst in mapping.items():
        pixels[at_color(src),:3]=rgb(dst)
    base=Image.fromarray(pixels)
    k=im.width*.393
    def xy(name):
        x,y,_=row['joints'][name]['p']
        return im.width*.485+k*x,im.height*.859-k*(y+.60)
    if role=='wool-moor':
        under=base.copy();d=ImageDraw.Draw(under)
        hx,hy=xy('head')
        for sign in (-1,1):
            x=hx+sign*.40*k;y=hy-.245*k
            oval(d,x,y,.13*k,.12*k,'#765342')
            oval(d,x,y,.104*k,.096*k,'#c6a27a')
            for n in range(4):
                r=(.083-.014*n)*k
                d.arc((x-r,y-r,x+r,y+r),25+30*n,242+30*n,fill='#876342',width=max(1,int(k*.008)))
        base=Image.composite(base,under,Image.fromarray((painted*255).astype('uint8')))
    badge=base.copy();d=ImageDraw.Draw(badge)
    x,y=xy('knot')
    if season=='scarf-spring':
        for n in range(5):
            a=n*math.tau/5
            oval(d,x+.028*k*math.cos(a),y+.028*k*math.sin(a),.020*k,.020*k,'#f5e8aa')
        oval(d,x,y,.016*k,.016*k,'#dd904b')
    elif season=='scarf-summer':
        for n in range(3):
            yy=y+n*.018*k
            d.arc((x-.04*k,yy-.03*k,x+.04*k,yy+.02*k),15,165,fill='#fff6cc',width=max(1,int(k*.008)))
    elif season=='scarf-autumn':
        d.polygon([(x-.04*k,y+.025*k),(x,y-.045*k),(x+.06*k,y-.035*k),(x+.02*k,y+.025*k)],fill='#f2d58f')
        d.line((x-.04*k,y+.025*k,x+.04*k,y-.025*k),fill='#955534',width=max(1,int(k*.006)))
    else:
        for n in range(3):
            a=n*math.pi/3;vx=.052*k*math.cos(a);vy=.052*k*math.sin(a)
            d.line((x-vx,y-vy,x+vx,y+vy),fill='#f9f7ff',width=max(1,int(k*.009)))
    # A badge cannot draw over the face where the original scarf is occluded.
    return Image.composite(badge,base,Image.fromarray(((at_color('#1eac98')|at_color('#097871'))*255).astype('uint8')))


def run(out):
    if out.exists():
        raise FileExistsError('choose a fresh capture directory')
    rows=json.loads(subprocess.check_output([str(executable()),'wardrobe','42','cases/lamb.json','none'],cwd=ROOT))
    by={(r['role'],r['action'],r['season']):r for r in rows}
    if set(by)!={(r,a,s) for r in ROLES for a in ACTIONS for s in SEASONS} or len(rows)!=24:
        raise ValueError('duplicate or missing native states')
    out.mkdir(parents=True)
    background=landscape('B',42)
    sheet=Image.new('RGB',(4*176,6*202),'#142333')
    d=ImageDraw.Draw(sheet)
    evidence=[]
    for y,(role,action) in enumerate((r,a) for r in ROLES for a in ACTIONS):
        for x,season in enumerate(SEASONS):
            row=by[role,action,season]
            if row['slots'][1:3]!=['wool-'+role,'scarf-'+season] or not (row['rollback'] and row['poseUnchanged']):
                raise ValueError('native state mismatch')
            im=render_frame(background,row)
            name=f'{role}-{action}-{season}.png'
            im.save(out/name)
            # A torso crop makes the knot and face legible; independent full-size PNGs are kept.
            thumb=ImageOps.contain(im.crop((100,285,662,874)).convert('RGB'),(170,176),Image.Resampling.LANCZOS)
            sheet.paste(thumb,(x*176+(176-thumb.width)//2,y*202+3))
            d.text((x*176+5,y*202+182),f'{role} · {action} · {season}',fill='#e2e9dd')
            evidence.append({'file':name,'sha256Pixels':hashlib.sha256(im.tobytes()).hexdigest(),
                             'size':list(im.size),'role':role,'action':action,'season':season,
                             'atUs':row['atUs'],'slots':row['slots'],'rollback':True,'poseUnchanged':True,
                             'root':row['joints']['body'],'leftTip':row['joints']['tipL']['p']})
    if len({r['sha256Pixels'] for r in evidence})!=24:
        raise ValueError('distinct selections unexpectedly collapsed to identical pictures')
    sheet.save(out/'contact.webp',lossless=False,quality=88,method=4)
    (out/'manifest.json').write_text(json.dumps({'path':'native C++ pose/slot → CPU raster',
        'seed':42,'physical':False,'independentlyReviewed':False,'captures':evidence},indent=2)+'\n','utf8')
    return evidence


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    print('Rendered',len(run(parser.parse_args().out)),'independent PNG files')
