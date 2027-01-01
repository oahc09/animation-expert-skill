"""Presentation-only sheep study. Read the original replay without altering its rig or events."""
import json
import math
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw
from tools.scene_art import landscape, oval, star
from tools.verification import digest

W,H=768,960
K=W*.393
X,G=W*.485,H*.859
SIN,COS=math.sin,math.cos


def smooth(t):
    u=max(0,min(1,t))
    return u*u*(3-2*u)


def pulse(t,a,b,c):
    return smooth((t-a)/(b-a))-smooth((t-b)/(c-b))


def follow(value,velocity,target,omega,dt):
    # Critical damping, exact for a constant target over the sample interval.
    d=value-target
    m=velocity+omega*d
    decay=math.exp(-omega*dt)
    return target+(d+m*dt)*decay,(velocity-omega*m*dt)*decay


def motion(rows,strength):
    trigger,=[i for i,f in enumerate(rows) if 'touch' in f['events']]
    ear=(0,0)
    cloth=(0,0)
    history=[0.]*7
    for i,f in enumerate(rows):
        t=i-trigger
        # Local frame numbers. Do not guess the user's tap ahead of time.
        prep=pulse(t,0,4,7)
        land=pulse(t,23,26,31)
        stretch=pulse(t,4,7,13)+.68*pulse(t,18,22,26)
        u=max(0,min(1,(t-7)/16))
        lift=4*u*(1-u)*.39
        recoil=.014*pulse(t,27,31,38)
        bend=strength*(.075*prep+.085*land-recoil)
        sy=1+strength*(.083*stretch-.116*prep-.13*land+.023*pulse(t,27,31,38))
        wind=f['wind']
        ear=follow(*ear,strength*(lift-bend),21,1/30)
        cloth=follow(*cloth,wind,12,1/30)
        history=[cloth[0],*history[:6]]
        yield dict(atUs=f['atUs'],events=f['events'],lift=lift,bend=bend,sy=sy,sx=1/sy,
                   lag=ear[0]-strength*(lift-bend),wind=cloth[0],windHistory=history,phase=t,
                   hoofY=G-K*(.075+lift),strength=strength)


def paint(bg,f,p,fx=None):
    im=bg.copy()
    d=ImageDraw.Draw(im,'RGBA')
    def dot(x,y,a,b,c):
        oval(d,x,y,a,b,c)
    def stroke(a,b,r,c):
        d.line([a,b],fill=c,width=round(2*r))
        for q in (a,b):
            dot(*q,r,r,c)
    def pos(b):
        return f['joints'][b]['p'][:2]
    t=p['phase']
    sec=int(f['atUs'])/1e6
    wind=p['wind']
    lag=p['lag']
    lift=p['lift']
    sx,sy=p['sx'],p['sy']
    x=X+K*(.027*wind+.022*SIN(math.pi*max(0,min(1,(t-7)/16))))
    y=G-K*(.60+lift-p['bend'])
    ink,cream,wool,shade='#302a39','#ffefc9','#fff9e6','#d9b990'
    coral=f['slots'][2]=='coral'
    red,dark,light=('#ef6549','#ac353a','#ff9874') if coral else ('#23b8a5','#08716c','#86ebcf')
    # Fixed floor and contact anchors; the shadow shrinks during flight.
    for j in range(8,0,-1):
        dot(X,G,145*(1-.78*lift)*(.62+.05*j),4+2*j,(5,24,46,int(22-39*lift)))
    if fx:
        fx.ground(d,p)
    for s in (-1,1):
        foot_x=X+s*K*(.20-.045*lift)
        fy=p['hoofY']
        stroke((x+s*58,y+69*sy),(foot_x,fy),20,'#66464d')
        dot(foot_x,fy,26,19,ink)
        dot(foot_x-6,fy-7,10,4,'#735466')
    dot(x+133*sx,y+55*sy+lag*80,35,34,cream)
    for layer,c in ((10,shade),(0,cream)):
        for j in range(11):
            a=j*math.tau/11
            dot(x+103*sx*COS(a),y+(32+69*SIN(a))*sy+layer,40*sx,40*sy,c)
    dot(x,y+24*sy,122*sx,89*sy,cream)
    dot(x-9,y+32*sy,102*sx,66*sy,wool)
    if fx:
        fx.coat(d,x,y,p)
    # A tapered cloth strip. Phase travels from the knot to the free end.
    knot=(x+75*sx,y+11)
    strip=[knot]
    for i in range(27):
        u=i/26
        j=min(5,int(6*u))
        v,w=p['windHistory'][j:j+2]
        gust=v+(w-v)*(6*u-j)
        wave=SIN(9*sec-6*u)*gust
        angle=.35-1.02*gust+u*(.99-.38*gust+4.2*lag)+.53*wave
        ax,ay=strip[-1]
        strip.append((ax+5*COS(angle),ay+5*SIN(angle)))
    for off,c in ((6,dark),(0,red)):
        for j,(a,b) in enumerate(zip(strip,strip[1:])):
            stroke((a[0],a[1]+off),(b[0],b[1]+off),18-j*.23,c)
    for j in (20,21):
        ax,ay=strip[j]
        bx,by=strip[j+1]
        stroke((ax-2.35*(by-ay),ay+2.35*(bx-ax)),(ax+2.35*(by-ay),ay-2.35*(bx-ax)),2,light)
    dot(x,y+5,109*sx,35,dark)
    dot(x,y-4,114*sx,31,red)
    dot(*knot,26,24,dark)
    dot(knot[0]-2,knot[1]-5,23,21,red)
    dot(knot[0]-8,knot[1]-12,10,5,light)
    # Derive the head frame from the replay's ear anchors. Remove original root rotation.
    def angle(left,right):
        a,b=pos(left),pos(right)
        return math.atan2(b[1]-a[1],b[0]-a[0])
    root=angle('hoofL','hoofR')
    tilt=angle('earL','earR')-root+.07*wind+.36*lag
    head=pos('head')
    hx=x+K*(.024*wind-.07*lag)
    hy=y-K*(math.dist(head,pos('body'))+.49*lag-.39*p['bend'])
    def local(a,b):
        return hx+a*COS(tilt)+b*SIN(tilt),hy-a*SIN(tilt)+b*COS(tilt)
    for s,side in [(-1,'L'),(1,'R')]:
        joint=pos('ear'+side)
        tip=pos('tip'+side)
        a=math.atan2(tip[1]-joint[1],tip[0]-joint[0])-root-tilt+s*lag*2.8
        base=local(97*s,-24)
        end=local(97*s+K*math.dist(tip,joint)*COS(a),-24-K*math.dist(tip,joint)*SIN(a))
        stroke(base,end,34,ink)
        stroke(tuple(.55*v+.45*w for v,w in zip(base,end)),end,18,'#e99481')
    dot(hx,hy,129,108,cream)
    dot(*local(0,14),104,86,ink)
    for j in range(5):
        a,b=pos('lock'+str(j))
        dx,dy=(a-head[0])*K,(b-head[1])*K
        center=(hx+dx*COS(root)+dy*SIN(root),hy-dy*COS(root)+dx*SIN(root))
        dot(center[0],center[1]+7,42,41,shade)
        dot(*center,43,41,wool)
        if fx:
            fx.curl(d,*center,j,p)
    if fx:
        fx.face(d,local,p)
        return im
    for s in (-1,1):
        cx,cy=local(44*s,13)
        dot(*local(69*s,39),15,6,'#c87576')
        if f['eye']:
            d.arc((cx-13,cy-9,cx+13,cy+9),0,180,fill=wool,width=5)
        else:
            dot(cx,cy,11,15,wool)
            dot(cx+2+3*wind,cy+1+lag*22,7,10,'#171726')
            dot(cx-1+3*wind,cy-4+lag*22,3,3,'white')
    nx,ny=local(0,37)
    dot(nx,ny,11,7,'#f7c5a9')
    for s in (-1,1):
        cx=nx+s*11
        d.arc((cx-11,ny-4,cx+11,ny+16),0,180,fill='#f7c5a9',width=4)
    if abs(f['wind'])>.05:
        for u,v in f['particles']:
            star(d,W*u,H*(.18+.5*v),6,'#f7e89f')
    return im


def run(args):
    src=Path('out/replay/B')
    trace=src/'trace.json'
    data=json.loads(trace.read_bytes())
    rows=data['frames']
    if (data['meta']['case']!='B' or len(rows)!=211 or data['meta']['disabled']!='none'
            or any(abs(int(f['atUs'])-i*1e6/30)>1 for i,f in enumerate(rows))):
        raise ValueError('replay the unmodified B case at 30 fps first')
    if not 0<=args.strength<=1.5:
        raise ValueError('strength must be between 0 and 1.5')
    out=args.out
    if out.resolve().is_relative_to(Path('fixtures').resolve()):
        raise ValueError('keep study outputs outside fixtures')
    out.mkdir(parents=True,exist_ok=False)
    bg=landscape('B',int(data['meta']['seedId']))
    poses=list(motion(rows,args.strength))
    encode=['-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart']
    cmd=['ffmpeg','-v','error','-n','-f','rawvideo','-pixel_format','rgb24','-video_size','1536x960',
         '-framerate','30','-i','pipe:0',*encode,out/'compare.mp4',
         '-vf','crop=768:960:768:0',*encode,out/'sheep.mp4']
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i,(f,p) in enumerate(zip(rows,poses)):
            pair=Image.new('RGB',(2*W,H))
            with Image.open(src/f'{i:04}.png') as raw:
                pair.paste(raw,(0,0))
            pair.paste(paint(bg,f,p),(W,0))
            proc.stdin.write(pair.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise ValueError('encoding failed')
    report=dict(scope='visual-study',source=digest(trace),strength=args.strength,frames=poses)
    (out/'motion.json').write_text(json.dumps(report,allow_nan=False)+'\n','utf8')
    print(out,len(poses),'frames',sum(len(f['events']) for f in poses),'events')
    return 0
