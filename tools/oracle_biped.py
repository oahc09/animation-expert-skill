"""Offline C reference. Solve the codec as scalar angular curves, then project solid boxes."""
from functools import lru_cache
import hashlib
import json
from math import cos,sin
from pathlib import Path
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont

from tools.oracle_motion import biped_frames,rotation_x,stride_angles


def packed_grid(a):
    lo,hi=min(a),max(a)
    if lo==hi:
        return a
    return lo+(hi-lo)*np.floor((a-lo)/(hi-lo)*65535+.5)/65535


@lru_cache(maxsize=2)
def tracks(right):
    times=np.arange(33)*31250
    values=np.array([stride_angles(t/1e6,right) for t in times]).T
    grid=np.arange(65)*15625
    truth=np.array([np.interp(grid,times,v) for v in values])
    fit=truth.copy()
    def allowed():
        # Planar complex links give the FK endpoint directly, before foot locking.
        def coordinates(v):
            hip,knee,arm=v
            thigh=.5*np.exp(1j*hip)
            return np.array([thigh,thigh+.5*np.exp(1j*(hip+knee)),.54*np.exp(1j*arm)])
        error=fit-truth
        angles=np.vstack((error,error[0]+error[1]))
        return (np.max(np.abs(np.degrees(angles)))<=.1 and
                np.max(np.abs(coordinates(fit)-coordinates(truth)))<=.001)
    result=[]
    for n,curve in enumerate(values):
        retained=[0]
        for i in range(1,32):
            subset=retained+list(range(i+1,33))
            fit[n]=np.interp(grid,times[subset],curve[subset])
            if not allowed():
                retained.append(i)
        retained.append(32)
        t=times[retained]
        half=curve[retained]/2
        x=np.array([sin(a) for a in half])
        w=np.array([cos(a) for a in half])
        compressed=np.floor(packed_grid(t)+.5),2*np.arctan2(packed_grid(x),packed_grid(w))
        fit[n]=np.interp(grid,*compressed)
        if not allowed():
            compressed=t,curve[retained]
            fit[n]=np.interp(grid,*compressed)
        result.append(compressed)
    return result


def sampled(seconds,right):
    sample=round(seconds*1e6)%1000000
    def value(track):
        return np.interp(sample,*track)
    hip,knee,arm=tracks(right)
    if 1<=seconds<2:
        # Baked upper-body samples are on an unquantized 32-interval grid.
        grid=np.arange(33)*31250
        swing=np.interp(sample,grid,np.interp(grid,*arm))
    else:
        swing=value(arm)
    return value(hip),value(knee),swing


def boxes(long):
    accent=(73,216,203) if long else (255,153,81)
    ink=(37,54,73)
    shell=(234,242,240)
    yield 'pelvis',(0,0,0),(.42,.18,.25),ink
    yield 'torso',(0,0,0),(.44,.40,.28),shell
    yield 'torso',(0,.03,.148),(.3,.12,.02),accent
    yield 'head',(0,.064,0),(.42,.34,.37),accent
    yield 'head',(0,.069,.185),(.35,.17,.045),ink
    length=.6 if long else .5
    for side,sign in [('L',-1),('R',1)]:
        yield 'head',(.086*sign,.07,.217),(.037,.07,.02),(197,255,255)
        yield side+'Hip',(0,-length/2,0),(.179,length,.18),ink
        yield side+'Knee',(0,-length/2,0),(.179,length,.18),shell
        yield side+'Knee',(0,0,0),(.156,.14,.156),ink
        yield side+'Foot',(0,0,.055),(.19,.122,.321),accent
        yield side+'Shoulder',(0,-.135,0),(.14,.27,.18),accent
        yield side+'Elbow',(0,-.11,0),(.128,.235,.14),shell
        yield side+'Hand',(0,0,0),(.15,.13,.15),ink


def project(layer,depth,center,axes,dimensions,color,origin):
    # Intersect each pixel's parallel viewing ray with the selected box plane.
    # OpenCV defines the common edge inclusion convention for both renderers.
    half=axes*np.array(dimensions)/2
    for k in (2,1,0):
        normal=axes[:,k]
        if abs(normal[2])<1e-6:
            continue
        if normal[2]<0:
            normal=-normal
        intensity=.66+.47*max(0,normal@[-.45,.72,.51])
        paint=np.minimum(255,np.array(color)*intensity).astype(np.uint8)
        u,v=np.delete(half,k,axis=1).T
        for side in (-1,1):
            face=center+side*half[:,k]
            polygon=np.array([face-u-v,face+u-v,face+u+v,face-u+v])
            xy=polygon[:,:2]*[268,-268]+origin
            lo=np.maximum(0,np.floor(xy.min(axis=0)).astype(int))
            hi=np.minimum([1200,800],np.ceil(xy.max(axis=0)).astype(int)+1)
            x0,y0=lo
            x1,y1=hi
            if x0>=x1 or y0>=y1:
                continue
            region=np.zeros((y1-y0,x1-x0),np.uint8)
            cv2.fillConvexPoly(region,np.rint(xy-lo).astype(np.int32),1)
            xs=(np.arange(x0,x1)-origin[0])/268
            ys=(origin[1]-np.arange(y0,y1))/268
            z=(face@normal-normal[0]*xs-normal[1]*ys[:,None])/normal[2]
            patch=depth[y0:y1,x0:x1]
            nearer=(region!=0)&(z>patch)
            patch[nearer]=z[nearer]
            layer[y0:y1,x0:x1][nearer]=paint


def render(background,row):
    image=background.copy()
    clock=int(row['logicalUs'])/1e6
    yaw=.30*(clock+max(0,clock-2))-.94
    camera=rotation_x(.19)@np.array([[cos(yaw),0,sin(yaw)],[0,1,0],[-sin(yaw),0,cos(yaw)]])
    for long,prefix in enumerate(('base.','long.')):
        x=315+570*long+int(row['roots'][prefix]['p'][0]*34)
        ImageDraw.Draw(image).ellipse((x-158,612,x+158,672),'#102436')
        depth=np.full((800,1200),-np.inf,dtype=np.float32)
        layer=np.array(image)
        for key,offset,size,color in boxes(long):
            obj=row['joints'][prefix+key]
            a,b,c,w=obj['q']
            skew=np.array([[0,-c,b],[c,0,-a],[-b,a,0]])
            axes=camera@(np.eye(3)+2*skew@(skew+w*np.eye(3)))
            center=camera@obj['p']+axes@offset
            project(layer,depth,center,axes,size,color,(x,628))
        image=Image.fromarray(layer)
        ImageDraw.Draw(image).text((x,730),'LONG LEG   /   1.2x' if long else 'STANDARD',
            font=ImageFont.load_default(size=22),fill='#49d8cb' if long else '#ff9951',anchor='mm')
    return image


def build(out):
    plate=Path('fixtures/input-C/studio.png')
    if hashlib.sha256(plate.read_bytes()).hexdigest()!='a482074aaa3d4b3d76e17e1fd66f364359e25a10430f50607b4e98cf9b52964a':
        raise ValueError('review C background')
    out.mkdir(parents=True,exist_ok=False)
    frames=[]
    with Image.open(plate) as sky:
        for index,row in enumerate(biped_frames(sampled)):
            row['image']=f'{index:04}.png'
            render(sky,row).save(out/row['image'])
            frames.append(row)
    assets=json.loads(Path('sources/assets.json').read_text('utf8'))
    tags=assets['cases/lamb.json']+assets['tools/scene_art.py']
    meta=dict(case='C',seedId='42',path='cpu',colorSpace='sRGB',alpha='straight',camera='ortho',
              assetHash=hashlib.sha256(tags.encode()).hexdigest(),size=[1200,800],oracle='biped-v1')
    (out/'trace.json').write_text(json.dumps(dict(meta=meta,frames=frames),allow_nan=False,
        separators=(',',':'))+'\n',encoding='utf8',newline='\n')
    print('C',len(frames),'samples')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    build(parser.parse_args().out)
