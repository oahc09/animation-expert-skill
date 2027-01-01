"""Original procedural scene geometry, in pixels. 3D uses a Y-up orthographic camera."""
import math
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TAU=math.tau
SIZES={'A':(1264,2800),'B':(768,960),'C':(1200,800),'D':(768,960)}


def oval(d,x,y,w,h,fill):
    d.ellipse((x-w,y-h,x+w,y+h),fill)


def star(d,x,y,r,color):
    d.polygon([(x+math.cos(i*TAU/8)*r*(.28 if i%2 else 1),
                y+math.sin(i*TAU/8)*r*(.28 if i%2 else 1)) for i in range(8)],color)


def landscape(case,seed):
    w,h=SIZES[case]
    colors=['#102342','#275478','#70b4bb','#ffcd97'] if case!='C' else ['#132438','#254155','#416173','#70949c']
    y=np.linspace(0,1,h)
    rgb=np.stack([np.interp(y,[0,.36,.63,.79],[int(c[i:i+2],16) for c in colors])
                  for i in (1,3,5)],axis=1).astype(np.uint8)
    im=Image.fromarray(np.repeat(rgb[:,None,:],w,axis=1))
    d=ImageDraw.Draw(im,'RGBA')
    rng=random.Random(seed)
    for i in range(170):
        x,y=rng.random()*w,rng.random()*h*.6
        r=rng.uniform(.0006,.002)*w
        if i%16==0:
            star(d,x,y,3*r,'#fff3c7')
        else:
            oval(d,x,y,r,r,(251,246,204,150))
    if case=='C':
        d.rectangle((0,.72*h,w,h),'#203647')
        for i in range(16):
            d.line((w*.5+(i-8)*66,.72*h,w*.5+(i-8)*130,h),'#344e60',2)
        for t in [.73,.77,.83,.91]:
            d.line((0,t*h,w,t*h),'#344e60',2)
        return im
    x,y=w*.24,h*.21
    for i in range(10,0,-1):
        r=w*(.087+i*.012)
        oval(d,x,y,r,r,(255,215,147,6))
    oval(d,x,y,w*.089,w*.089,'#ffefc8')
    for i in range(8):
        a,b=rng.random()*w,h*(.33+.31*rng.random())
        oval(d,a,b,w*.16,h*.005,(255,238,191,65))
    for level,color in enumerate(['#456681','#2f536d','#21435a','#123345']):
        ridge=[]
        for i in range(81):
            u=i/80
            v=.60+level*.058+.047*math.sin(7*u+level*3)+.022*math.cos(16*u+level)
            ridge.append((w*u,h*v))
        d.polygon(ridge+[(w,h),(0,h)],color)
        if level>=2:
            for px,py in ridge:
                height=rng.uniform(.02,.09)*h
                for k in range(3):
                    a=height*(.6+.2*k)
                    d.polygon([(px,py-height+.22*k*height),(px-a*.20,py-.45*height+.27*k*height),
                               (px+a*.20,py-.45*height+.27*k*height)],color)
    oval(d,.35*w,1.18*h,1.4*w,.396*h,'#32665f')
    oval(d,.75*w,1.24*h,1.28*w,.407*h,'#20534f')
    for _ in range(350):
        x,y=rng.random()*w,h*(.86+.14*rng.random())
        r=rng.uniform(.002,.007)*w
        d.line((x,y,x+r,y-r*2),'#428274',max(1,int(r/2)))
        if rng.random()<.18:
            oval(d,x+r,y-2*r,r,r,rng.choice(['#e7c065','#fff3c7','#ee9277']))
    return im


def comet(size,index):
    w,h=size
    fg=Image.new('RGBA',size)
    d=ImageDraw.Draw(fg)
    def pos(u):
        return w*(.5+.35*math.cos(TAU*u)),h*(.29+.12*math.sin(TAU*u))
    for j in range(44,0,-1):
        k=1-j/45
        x,y=pos((index-j*.22)/60)
        r=w*(.002+.011*k)
        oval(d,x,y,r,r,(255,199,112,int(202*k)))
    x,y=pos(index/60)
    star(d,x,y,w*.035,'#fff3b6')
    oval(d,x,y,w*.011,w*.011,'#ffffff')
    return fg,(round(x),round(y))


def lamb(im,f,after_scarf=None):
    w,h=im.size
    d=ImageDraw.Draw(im,'RGBA')
    px=w*.485
    ground=h*.859
    k=w*.393
    def xy(bone):
        x,y,_=f['joints'][bone]['p']
        return px+k*x,ground-k*(y+.60)
    def spot(center,rx,ry,color):
        oval(d,*center,rx*k,ry*k,color)
    def capsule(a,b,r,color):
        d.line((a,b),fill=color,width=int(2*r*k))
        for p in (a,b):
            spot(p,r,r,color)
    shadow='#d9caa6'
    cream='#fff2cf'
    wool='#fff8e3'
    ink='#302a39'
    x,y=xy('body')
    spot((x,ground),.48,.064,(5,32,46,99))
    for side in 'LR':
        foot,hoof=xy('foot'+side),xy('hoof'+side)
        capsule((foot[0],foot[1]-.09*k),hoof,.07,'#594353')
        spot(hoof,.086,.061,ink)
    spot(xy('tail'),.115,.117,cream)
    for j in range(11):
        t=j*TAU/11
        a=x+.34*k*math.cos(t)
        b=y+.11*k+.23*k*math.sin(t)
        spot((a,b+.033*k),.132,.135,shadow)
        spot((a,b),.132,.135,cream)
    spot((x,y+.08*k),.401,.294,cream)
    spot((x-.045*k,y+.12*k),.332,.204,wool)
    scarf='#ef6549' if f['slots'][2]=='coral' else '#1eac98'
    dark='#b53636' if f['slots'][2]=='coral' else '#097871'
    knot=xy('knot')
    end=(knot[0]+(.20+f['wind']*.22)*k,knot[1]+(.20-.22*abs(f['wind']))*k)
    capsule(knot,end,.062,dark)
    spot((x,y+.015*k),.363,.114,dark)
    spot((x,y-.014*k),.377,.10,scarf)
    spot(knot,.087,.076,scarf)
    if after_scarf is not None:after_scarf(im,k,knot)
    for side in 'LR':
        a,b=xy('ear'+side),xy('tip'+side)
        capsule(a,b,.112,ink)
        capsule((a[0]*.6+b[0]*.4,a[1]*.6+b[1]*.4),b,.063,'#e69483')
    head=xy('head')
    spot(head,.427,.359,cream)
    spot((head[0],head[1]+.048*k),.345,.285,ink)
    for j in range(5):
        point=xy('lock'+str(j))
        spot((point[0],point[1]+.022*k),.139,.135,shadow)
        spot(point,.141,.135,wool)
    a,b=xy('eyes')
    for side in (-1,1):
        cx=a+side*k*.145
        spot((a+side*.226*k,b+.09*k),.049,.021,'#bb7075')
        if f['eye']:
            d.arc((cx-.041*k,b-.04*k,cx+.041*k,b+.025*k),0,180,fill=wool,width=6)
        else:
            spot((cx,b),.034,.046,wool)
            spot((cx+.004*k,b+.006*k),.021,.028,'#181828')
            spot((cx-.003*k,b-.01*k),.008,.009,'white')
    x,y=xy('nose')
    spot((x,y),.037,.023,'#f7c5a9')
    for side in (-1,1):
        cx=x+side*k*.037
        d.arc((cx-.037*k,y-.015*k,cx+.037*k,y+.053*k),0,180,fill='#f7c5a9',width=4)
    if abs(f['wind'])>.05:
        for u,v in f['particles']:
            star(d,w*u,h*(.18+.5*v),w*.008,'#f7e89f')
    f['keypoints']={name:xy(name) for name in ('tipL','tipR','footL','footR','nose')}


def rotation(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y)],
                     [2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x)],
                     [2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)]])


class Geometry:
    def __init__(self,im,origin,scale,orientation):
        self.image=im
        self.origin=origin
        self.scale=scale
        self.view=rotation([math.sin(.095),0,0,math.cos(.095)])@orientation
        self.polygons=[]

    def face(self,pts,color):
        p=np.asarray(pts)@self.view.T
        normal=np.cross(p[1]-p[0],p[2]-p[0])
        normal/=max(1e-9,np.linalg.norm(normal))
        if normal[2]<0:
            normal=-normal
        brightness=.66+.47*max(0,np.dot(normal,[-.45,.72,.51]))
        c=tuple(min(255,int(brightness*int(color[i:i+2],16))) for i in (1,3,5))
        pixels=[(self.origin[0]+self.scale*x,self.origin[1]-self.scale*y) for x,y,_ in p]
        if normal[2]>1e-6:
            self.polygons.append((p[0,2],np.array(pixels),normal,c))

    def box(self,joint,offset,dimensions,color):
        r=rotation(joint['q'])
        verts=[]
        for index in range(8):
            v=np.array([1 if index & 1<<i else -1 for i in range(3)])
            verts.append(joint['p']+r@(v*np.array(dimensions)*.5+offset))
        for face in ((0,1,3,2),(4,5,7,6),(0,1,5,4),(2,3,7,6),(0,2,6,4),(1,3,7,5)):
            self.face([verts[i] for i in face],color)

    def finish(self):
        # Faces are planar in orthographic projection. Resolve depth per pixel,
        # including intersecting parts such as the visor and helmet.
        w,h=self.image.size
        z=np.full((h,w),-np.inf,dtype=np.float32)
        layer=np.zeros((h,w,4),dtype=np.uint8)
        for depth,points,normal,color in self.polygons:
            x0,y0=np.maximum(0,np.floor(points.min(axis=0)).astype(int))
            x1,y1=np.minimum((w,h),np.ceil(points.max(axis=0)).astype(int)+1)
            if x0>=x1 or y0>=y1:
                continue
            cover=np.zeros((y1-y0,x1-x0),np.uint8)
            cv2.fillConvexPoly(cover,np.rint(points-[x0,y0]).astype(np.int32),1)
            a,b=points[0]
            yy,xx=np.ogrid[y0:y1,x0:x1]
            dz=(normal[1]*(yy-b)-normal[0]*(xx-a))/(self.scale*normal[2])
            old=z[y0:y1,x0:x1]
            visible=(cover!=0)&(depth+dz>old)
            old[visible]=(depth+dz)[visible]
            layer[y0:y1,x0:x1][visible]=(*color,255)
        rgba=Image.fromarray(layer)
        self.image.paste(rgba,(0,0),rgba)


def crystal(im,f):
    node=f['joints']['crystal']
    x,y,_=node['p']
    center=(im.width*(.49+x*.45),im.height*(.56-y*.48))
    geo=Geometry(im,center,im.width*.094,rotation(node['q']))
    ring=[(math.cos(i*TAU/6)*.74,0,math.sin(i*TAU/6)*.74) for i in range(6)]
    for i in range(6):
        for tip,col in [(1.15,'#82fff2'),(-1.21,'#369dd9')]:
            geo.face([ring[i-1],ring[i],(0,tip,0)],col)
    geo.finish()
    f['keypoints']['crystal']=center


def robots(im,f):
    d=ImageDraw.Draw(im)
    for variant,prefix in enumerate(('base.','long.')):
        x=315+570*variant
        y=628
        root=f['roots'][prefix]
        x+=int(34*root['p'][0])
        camera=rotation([0,math.sin(-.47),0,math.cos(-.47)])
        geo=Geometry(im,(x,y),268,camera@rotation(root['q']))
        accent=['#ff9951','#49d8cb'][variant]
        dark='#253649'
        white='#eaf2f0'
        oval(d,x,y+14,158,30,'#102436')
        def box(n,o,s,c):
            geo.box(f['joints'][prefix+n],np.array(o),s,c)
        box('pelvis',(0,0,0),(.42,.18,.25),dark)
        box('torso',(0,0,0),(.44,.40,.28),white)
        box('torso',(0,.03,.148),(.30,.12,.02),accent)
        box('head',(0,.064,0),(.42,.34,.37),accent)
        box('head',(0,.069,.185),(.35,.17,.045),dark)
        for sign,side in [(-1,'L'),(1,'R')]:
            box('head',(.086*sign,.07,.217),(.037,.07,.02),'#c5ffff')
            length=.6 if variant else .5
            for name in ('Hip','Knee'):
                box(side+name,(0,-length*.5,0),(.179,length,.18),white if name=='Knee' else dark)
            box(side+'Knee',(0,0,0),(.156,.14,.156),dark)
            box(side+'Foot',(0,0,.055),(.19,.122,.321),accent)
            box(side+'Shoulder',(0,-.135,0),(.14,.27,.18),accent)
            box(side+'Elbow',(0,-.11,0),(.128,.235,.14),white)
            box(side+'Hand',(0,0,0),(.15,.13,.15),dark)
        geo.finish()
        d.text((x,730),('STANDARD','LONG LEG   /   1.2x')[variant],font=ImageFont.load_default(size=22),
               fill=accent,anchor='mm')
