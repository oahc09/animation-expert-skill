"""Offline presentation studies. All timing comes from existing B/C replays."""
import json
import math
from pathlib import Path
import random
import subprocess

from PIL import Image, ImageDraw
from tools.polish import motion, paint, pulse, smooth, X, G, K
from tools.scene_art import landscape, oval, star, SIZES
from tools.verification import digest

sin,cos=math.sin,math.cos


def expression(rows,i,p):
    t=p['phase']
    # Two frames to close and three to reopen around the replay's blink.
    lid=max((weight for j,weight in enumerate((.24,.72,1.,.77,.42,.13),-2)
             if 0<=i-j<len(rows) and rows[i-j]['eye']),default=0.)
    surprise=pulse(t,4,10,19)
    joy=pulse(t,10,18,31)
    gaze=pulse(t,-68,-58,-13)
    return dict(lid=max(lid,.93*pulse(t,21,25,29)),joy=joy,surprise=surprise,
                lookX=5*gaze-3*pulse(t,-147,-137,-96),
                lookY=-4*surprise+3*pulse(t,18,22,27)-2*gaze,
                time=i/30)


class Meadow:
    def __init__(self,seed):
        rng=random.Random(seed)
        self.bg=landscape('B',seed)
        d=ImageDraw.Draw(self.bg,'RGBA')
        for i in range(42,0,-1):
            oval(d,180,188,78+i*4,78+i*4,(255,219,150,2))
        self.grass=[(rng.randrange(768),rng.randrange(821,960),rng.uniform(8,33),
                     rng.uniform(-1,1),rng.random()*6) for _ in range(164)]
        self.lights=[(rng.randrange(768),rng.randrange(465,830),rng.random()*6) for _ in range(32)]

    def back(self,p):
        im=self.bg.copy()
        d=ImageDraw.Draw(im,'RGBA')
        t=p['time']
        for x,y,q in self.lights:
            a=x+14*sin(t+q)+32*p['wind']
            b=y+11*sin(t*1.7+q)
            lum=.5+.5*sin(q*7+t*3)
            for radius,opacity in [(11,12),(6,26),(2,240)]:
                oval(d,a,b,radius,radius,(255,233,144,int(opacity*lum)))
        return im

    def ground(self,d,p):
        for s in (-1,1):
            for j in range(6,0,-1):
                oval(d,X+s*60,G-3,21+4*j,3+j,(13,24,38,int(50*max(0,1-6*p['lift']))))

    def front(self,im,p,f):
        d=ImageDraw.Draw(im,'RGBA')
        time=p['time']
        for x,y,h,lean,q in self.grass:
            if abs(x-X)<95 and y<857:
                continue
            wave=p['windHistory'][int(5*x/768)]
            radius=abs(x-X)
            kick=pulse(p['phase']-radius/33,21,24,34)*max(0,1-radius/260)
            shift=h*(.45*lean+.15*sin(2*time+q)+.94*wave+math.copysign(kick,x-X))
            tip=(x+shift,y-h+.28*abs(shift))
            d.polygon([(x-3,y),(x+3,y),tip,(x+shift*.26-1,y-h*.6)],
                      (90,162,117,202) if q<3 else (28,102,95,220))
            if q<.8:
                oval(d,*tip,3,4,'#fbd796')
        u=(p['phase']-23)/18
        if 0<u<1:
            for i in range(18):
                sign=(-1)**i
                a=X+sign*(68+u*(46+11*i))
                b=G-(28+14*(i%5))*4*u*(1-u)
                star(d,a,b,(3+i%5)*(1-u),(255,223,137,int(230*(1-u))))
        if abs(f['wind'])>.05:
            for a,b in f['particles']:
                star(d,768*a,960*(.18+.5*b),6,'#f7e89f')
        return im

    def curl(self,d,x,y,j,p):
        # Nested lobes keep their samples attached to the tuft, including in wind.
        for n in range(6):
            a=-2.65+n*.48
            dx=32*cos(a)+3*p['wind']
            dy=31*sin(a)
            oval(d,x+dx,y+dy,14,14,'#fff8df')
        for r in range(42,3,-4):
            t=r/42
            oval(d,x-10*(1-t),y-12*(1-t),r,r,
                 (255,254-int(21*t*t),232-int(45*t*t)))
        d.arc((x-32,y-33,x+25,y+27),202,301,fill='#fffef5',width=4)
        d.arc((x-15,y-12,x+16,y+21),10+j*17,143+j*17,fill='#f5dcae',width=3)
        for n in range(9):
            a=n*.32-2.9
            px=x+42*cos(a)
            py=y+42*sin(a)
            d.arc((px-4,py-6,px+7,py+5),191,316,fill='#fffdfa',width=2)

    def coat(self,d,x,y,p):
        sx,sy=p['sx'],p['sy']
        for j in range(1,13):
            a=j*math.pi/13
            xx=x+108*sx*cos(a)
            yy=y+(31+64*sin(a))*sy
            for r,c in [(40,'#e0b585'),(37,'#f6d49b'),(33,'#ffebbd'),(26,'#fff6da')]:
                oval(d,xx-(40-r)*.65,yy-(40-r)*.88,r*sx,r*sy,c)
        oval(d,x-8,y+29*sy,110*sx,65*sy,'#fff3d0')
        for i in range(42):
            a=i*2.39996
            r=math.sqrt(i/42)
            xx=x+sx*112*r*cos(a)
            yy=y+sy*(55+46*r*sin(a))
            d.arc((xx-10,yy-8,xx+10,yy+9),20,148,fill='#f0d3a1',width=2)
            d.arc((xx-11,yy-10,xx+9,yy+7),192,274,fill='#fffdf3',width=2)
        for j in range(6):
            oval(d,x+3,y-5,106-j*6,50-j*2,(97,47,50,14))

    def face(self,d,local,p):
        joy,surprise,lid=p['joy'],p['surprise'],p['lid']
        for s in (-1,1):
            x,y=local(s*44,12)
            a,b=local(s*69,39)
            for r in range(21,3,-2):
                oval(d,a,b,r,r*.51,(255,131,126,int(16+20*joy)))
            for n in (-1,0,1):
                d.line((a+n*6,b+3,a+n*6+2,b-2),fill='#ffbba0',width=2)
            top=y-33-7*surprise+lid*6
            d.arc((x-14,top,x+14,top+15),197,343,fill='#dfa481',width=3)
            h=(17+4*surprise)*(1-lid)
            if h<4:
                d.arc((x-15,y-6,x+15,y+11),190,350,fill='#fff1d8',width=5)
            else:
                oval(d,x,y,14,h,'#fff4df')
                ix=x+p['lookX']
                iy=y+p['lookY']*(1-lid)
                oval(d,ix,iy,10,.78*h,'#ad755b')
                oval(d,ix,iy-1,8.5,.64*h,'#151528')
                oval(d,ix-3,iy-.37*h,3.8,min(4,h*.26),'white')
                oval(d,ix+4,iy+.25*h,1.7,1.7,'#a9ffff')
        x,y=local(0,35)
        oval(d,x,y,10,6,'#ffa98b')
        oval(d,x-2,y-2,5,2,'#ffdfbd')
        opening=max(surprise,joy)
        if opening>.1:
            w=6+13*joy
            h=3+opening*11
            oval(d,x,y+14,w,h,'#170f22')
            oval(d,x,y+14+.48*h,w*.73,h*.38,'#fa897e')
        for s in (-1,1):
            a=x+s*(10+joy*3)
            d.arc((a-11,y-2,a+11,y+13),0,180,fill='#ffd5ad',width=3)


def render(case,folder):
    src=Path('out/replay')/case
    path=src/'trace.json'
    trace=json.loads(path.read_bytes())
    rows=trace['frames']
    w,h=SIZES[case]
    meta=trace['meta']
    if (meta['case']!=case or meta['disabled']!='none' or len(rows)!={'B':211,'C':121}[case]
            or any(abs(int(r['atUs'])-i*1e6/30)>1 for i,r in enumerate(rows))):
        raise ValueError('replay the full case first')
    seed=int(meta['seedId'])
    bg=landscape(case,seed)
    if case=='B':
        meadow=Meadow(seed)
        poses=list(motion(rows,1))
    else:
        from tools.gait import track,draw,measure
        poses=track(rows)
        metrics=measure(poses)
        if any(max(m['slipM'],m['lengthErrorM'],m['penetrationM'])>1e-6 for m in metrics):
            raise ValueError('gait geometry check failed')
    options=['-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart']
    cmd=['ffmpeg','-v','error','-n','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{2*w}x{h}',
         '-framerate','30','-i','pipe:0',*options,folder/(case+'-compare.mp4'),
         '-vf',f'crop={w}:{h}:{w}:0',*options,folder/(case+'.mp4')]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i,(f,p) in enumerate(zip(rows,poses,strict=True)):
            pair=Image.new('RGB',(2*w,h))
            if case=='B':
                p.update(expression(rows,i,p))
                before=paint(bg,f,p)
                after=meadow.front(paint(meadow.back(p),f,p,meadow),p,f)
            else:
                with Image.open(src/f'{i:04}.png') as frame:
                    before=frame.convert('RGB')
                after=draw(bg,p)
            pair.paste(before,(0,0))
            pair.paste(after,(w,0))
            proc.stdin.write(pair.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise ValueError('encoding failed')
    report=dict(scope='offline-study',source=digest(path),frames=poses)
    if case=='C':
        report['metrics']=metrics
    (folder/(case+'.json')).write_text(json.dumps(report,allow_nan=False)+'\n','utf8')
    print(case,len(poses),'frames',flush=True)


def run(args):
    if args.out.resolve().is_relative_to(Path('fixtures').resolve()):
        raise ValueError('keep studies outside fixtures')
    args.out.mkdir(parents=True,exist_ok=False)
    for case in ('BC' if args.case=='all' else args.case):
        render(case,args.out)
    return 0
