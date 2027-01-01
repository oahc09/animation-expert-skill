"""Offline artwork reference for B and D. Uses analytical poses and frozen input layers."""
import json
import hashlib
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image,ImageDraw

from tools.oracle_motion import sheep_frames,rotation_x,rotation_z

ART=Path('fixtures/scene')
SCALE=301.824


def paint_actor(image,row):
    # Local drawing units have their origin on the body and positive Y down.
    pen=ImageDraw.Draw(image,'RGBA')
    bones={name:complex(372.48+SCALE*b['p'][0],824.64-SCALE*(b['p'][1]+.6))
           for name,b in row['joints'].items()}
    def bounds(p,w,h):
        return tuple(map(int,(p.real-SCALE*w,p.imag-SCALE*h,p.real+SCALE*w,p.imag+SCALE*h)))
    def shapes(origin,parts):
        for offset,w,h,color in parts:
            pen.ellipse(bounds(origin+offset*SCALE,w,h),color)
    def link(start,end,radius,color):
        pen.line([start.real,start.imag,end.real,end.imag],color,int(603.648*radius))
        for p in (start,end):
            pen.ellipse(bounds(p,radius,radius),color)
    ink,cream,light,shade='#302a39','#fff2cf','#fff8e3','#d9caa6'
    body=bones['body']
    pen.ellipse(bounds(complex(body.real,824.64),.48,.064),(5,32,46,99))
    for suffix in 'LR':
        toe=bones['hoof'+suffix]
        link(bones['foot'+suffix]-.09j*SCALE,toe,.07,'#594353')
        shapes(toe,[(0,.086,.061,ink)])
    shapes(bones['tail'],[(0,.115,.117,cream)])
    for alpha in np.arange(11)*math.tau/11:
        offset=complex(.34*math.cos(alpha),.11+.23*math.sin(alpha))
        shapes(body,[(offset+.033j,.132,.135,shade),(offset,.132,.135,cream)])
    shapes(body,[(.08j,.401,.294,cream),(-.045+.12j,.332,.204,light)])
    primary,lining={'mint':('#1eac98','#097871'),'coral':('#ef6549','#b53636')}[row['slots'][2]]
    knot=bones['knot']
    wind=row['wind']
    link(knot,knot+SCALE*complex(.2+.22*wind,.2-.22*abs(wind)),.062,lining)
    shapes(body,[(.015j,.363,.114,lining),(-.014j,.377,.10,primary)])
    shapes(knot,[(0,.087,.076,primary)])
    for suffix in 'LR':
        ear=bones['ear'+suffix]
        tip=bones['tip'+suffix]
        link(ear,tip,.112,ink)
        link(ear+.4*(tip-ear),tip,.063,'#e69483')
    shapes(bones['head'],[(0,.427,.359,cream),(.048j,.345,.285,ink)])
    for number in range(5):
        shapes(bones[f'lock{number}'],[(.022j,.139,.135,shade),(0,.141,.135,light)])
    for side in [-1,1]:
        eye=bones['eyes']+.145*SCALE*side
        shapes(bones['eyes'],[(side*.226+.09j,.049,.021,'#bb7075')])
        if row['eye']:
            pen.arc(bounds(eye-.0075j*SCALE,.041,.0325),0,180,light,6)
        else:
            shapes(eye,[(0,.034,.046,light),(.004+.006j,.021,.028,'#181828'),
                        (-.003-.01j,.008,.009,'#ffffff')])
    nose=bones['nose']
    shapes(nose,[(0,.037,.023,'#f7c5a9')])
    for side in [-1,1]:
        pen.arc(bounds(nose+SCALE*complex(side*.037,.019),.037,.034),0,180,'#f7c5a9',4)
    if abs(wind)>.05:
        d=.28/math.sqrt(2)
        template=[1,d+d*1j,1j,-d+d*1j,-1,-d-d*1j,-1j,d-d*1j]
        for u,v in row['particles']:
            points=[complex(u*768,172.8+480*v)+6.144*p for p in template]
            pen.polygon([(p.real,p.imag) for p in points],'#f7e89f')


def gem(image,row):
    # Orthographic ray intersection against all twelve facet planes in one tile.
    cx,cy=row['keypoints']['crystal']
    yaw=int(row['logicalUs'])/600000.
    sy,cyaw=math.sin(yaw),math.cos(yaw)
    matrix=rotation_x(.19)@np.array([[cyaw,0,sy],[0,1,0],[-sy,0,cyaw]])@rotation_z(.2)
    left,top=int(cx)-90,int(cy)-90
    yy,xx=np.mgrid[:180,:180]
    rays=np.stack(((xx+left-cx)/72.192,(cy-yy-top)/72.192,np.ones_like(xx)),axis=2)
    corners=[(.74*math.cos(i*math.pi/3),0,.74*math.sin(i*math.pi/3)) for i in range(6)]
    masks=[]
    colors=[]
    for a,b in zip(corners[-1:]+corners[:-1],corners):
        for height,rgb in ((1.15,[130,255,242]),(-1.21,[54,157,217])):
            tri=np.array([a,b,[0,height,0]])@matrix.T
            normal=np.linalg.solve(tri,np.ones(3))
            normal/=np.linalg.norm(normal)
            if normal[2]<0:
                normal=-normal
            if normal[2]<=1e-6:
                continue
            xy=tri[:,:2]*[72.192,-72.192]+[cx-left,cy-top]
            mask=np.zeros((180,180),np.uint8)
            cv2.fillConvexPoly(mask,np.rint(xy).astype(np.int32),1)
            plane=np.linalg.solve(np.column_stack((tri[:,:2],np.ones(3))),tri[:,2])
            masks.append(np.where(mask,rays@plane,-np.inf))
            value=.66+.47*max(0,normal@[-.45,.72,.51])
            colors.append(np.minimum(np.array(rgb)*value,255).astype(np.uint8))
    tile=np.array(image.crop((left,top,left+180,top+180)))
    covered=np.isfinite(np.max(masks,axis=0))
    tile[covered]=np.array(colors)[np.argmax(masks,axis=0)[covered]]
    image.paste(Image.fromarray(tile),(left,top))


def artwork(case):
    mixed=case=='D'
    atlas=[list(map(int,line.split())) for line in (ART/'stars.txt').read_text().splitlines()]
    with Image.open(ART/'sky.png') as sky,Image.open(ART/'stars.png') as stars:
        for row in sheep_frames(mixed):
            image=sky.copy()
            if mixed:
                x,y,w,h,u,v=atlas[row['frame']]
                patch=stars.crop((u,v,u+w,v+h))
                plate=image.crop((x,y,x+w,y+h)).convert('RGBA')
                image.paste(Image.alpha_composite(plate,patch),(x,y))
            paint_actor(image,row)
            if mixed:
                gem(image,row)
            yield row,image


def build(case,out):
    files=[ART/n for n in ('sky.png','stars.png','stars.txt')]+[Path('cases/lamb.json')]
    assets=json.loads(Path('sources/assets.json').read_text('utf8'))
    for path in files:
        data=path.read_bytes()
        if path.suffix!='.png':
            data=data.replace(b'\r\n',b'\n')
        if hashlib.sha256(data).hexdigest()!=assets[path.as_posix()]:
            raise ValueError('review input '+str(path))
    out.mkdir(parents=True,exist_ok=False)
    frames=[]
    saved={}
    for i,(row,image) in enumerate(artwork(case)):
        key=hashlib.sha256(image.tobytes()).hexdigest()
        if key not in saved:
            saved[key]=f'{i:04}.png'
            image.save(out/saved[key])
        row['image']=saved[key]
        frames.append(row)
    input_id=assets['cases/lamb.json']+assets['tools/scene_art.py']
    meta=dict(case=case,seedId='42',path='cpu',colorSpace='sRGB',alpha='straight',camera='ortho',
              assetHash=hashlib.sha256(input_id.encode()).hexdigest(),size=[768,960],oracle='sheep-v1')
    (out/'trace.json').write_text(json.dumps(dict(meta=meta,frames=frames),allow_nan=False,
        separators=(',',':'))+'\n',encoding='utf8',newline='\n')
    print(case,len(frames),'samples',len(saved),'unique images')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--case',choices=['B','D'],required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    build(args.case,args.out)
