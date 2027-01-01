"""Fixed-tick visual locomotion: contacts own root/legs; look and secondary reactions own upper joints."""
import argparse,csv,hashlib,json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.locomotion_case import simulate,measure,DT
from tools.polish import follow

LIMIT=math.radians(68)
def stimulus(tick):
    # Relative to character's forward (+Z), radians. Hold before the turn for time-response measurement.
    return 0. if tick<95 else .88 if tick<190 else -.88 if tick<340 else 2.4 if tick<430 else 0.

def step(state,target,omega):return follow(*state,target,omega,DT)

def apply(rows,legs,accessories=True,touch=True):
    neck=eye=left=right=tail=(0.,0.);out=[]
    for r in rows:
        tick=r['tick'];raw=stimulus(tick);goal=min(LIMIT,max(-LIMIT,raw))
        neck=step(neck,goal,12);eye=step(eye,goal,29)
        # Head-local ear splay lags behind the head's visible angular motion; a flank is touched at tick 500.
        pulse=.57 if touch and 500<=tick<519 else 0.
        left=step(left,.19*neck[0]-.085*neck[1]+pulse,6)
        right=step(right,-.19*neck[0]+.068*neck[1],7.5)
        tail=step(tail,-.29*neck[0]+.16*r['speed']*math.sin(r['phase'][0]),9)
        body=np.array(r['body']);shoulder=body+[0,.25,.24 if legs==4 else 0.]
        head=shoulder+[0,.095,.035];forward=lambda a:np.array([math.sin(a),0,math.cos(a)])
        side=forward(neck[0]+math.pi/2)
        eyes=[];ears=[]
        for sign,ear in [(-1,left),(1,right)]:
            base=head+sign*.093*side+np.array([0,.05,0])
            ear_tip=base+sign*.055*side+np.array([0,.094,0])+forward(neck[0])*(.03+(ear[0] if accessories else 0)*.19)
            ears.append([base.tolist(),ear_tip.tolist()])
            socket=head+sign*.055*side+.074*forward(neck[0]);eyes.append([socket.tolist(),(socket+.049*forward(eye[0])).tolist()])
        hind=body+[0,.05,-.27 if legs==4 else -.09]
        end=hind-.27*forward(tail[0] if accessories else 0)+[0,.12,0]
        out.append(dict(tick=tick,goal=goal,raw=raw,head=head.tolist(),neckYaw=neck[0],eyeYaw=eye[0],earL=left[0] if accessories else 0,earR=right[0] if accessories else 0,
                      ears=ears,eyes=eyes,tail=[hind.tolist(),end.tolist()],feet=r['feet'],support=r['support'],body=r['body']))
    return out

def measure_upper(rows,no_touch):
    first=next(r for r in rows if r['tick']==95)
    def half(k):return next(r['tick']-95 for r in rows[95:190] if r[k]>.44)
    return dict(eyeHalfTicks=half('eyeYaw'),headHalfTicks=half('neckYaw'),maxHeadAbs=max(abs(x['neckYaw']) for x in rows),
           unclampedTarget=max(abs(x['raw']) for x in rows),headAtLimit=rows[429]['neckYaw'],
           leftEarTouchChange=max(abs(a['earL']-b['earL']) for a,b in zip(rows,no_touch)),rightEarTouchChange=max(abs(a['earR']-b['earR']) for a,b in zip(rows,no_touch)),
           maxTailMotion=max(np.linalg.norm(np.array(r['tail'][1])-r['tail'][0]-[0,.12,-.27]) for r in rows))

def layout(poses,out):
    ticks=[86,107,156,212,414,519];cell=170;im=Image.new('RGB',(cell*len(ticks),380),'#0f2230');d=ImageDraw.Draw(im)
    for row,(n,rs) in enumerate(poses.items()):
        for col,tick in enumerate(ticks):
            r=rs[tick];cx=col*cell+cell//2;cy=row*190+91;p=np.array(r['body'])
            def proj(pt):
                x,y,z=np.array(pt)-p
                return (round(cx+122*(.78*x+.65*z)),round(cy+122*(-.93*y+.19*x-.23*z)))
            def line(a,b,color,width):d.line([proj(a),proj(b)],fill=color,width=width)
            def circle(p,r,color):x,y=proj(p);d.ellipse((x-r,y-r,x+r,y+r),fill=color)
            points=[*r['feet'],r['head'],*r['tail'],*(v for arr in (r['ears'],r['eyes']) for lr in arr for v in lr)]
            assert all(col*cell+5<proj(v)[0]<(col+1)*cell-5 and row*190+20<proj(v)[1]<row*190+163 for v in points), 'body cropped by case layout'
            legs=[]
            for j,f in enumerate(r['feet']):
                hip=p+[(-1 if j%2==0 else 1)*.10,0,(.19 if j>=2 else -.19) if n==4 else 0]
                knee=(hip+f)*.5+np.array([0,.04,.09 if j<2 else -.09]);legs.append((hip,knee,f))
            for i,(a,b,c) in enumerate(legs):
                line(a,b,'#aac9d5',5);line(b,c,'#60919f',4);circle(c,4,'#eafd83' if r['support'][i] is not None else '#7590a1')
            line(*r['tail'],'#d69d65',5)
            bodyA=p+[0,.01,-.24 if n==4 else -.035];bodyB=p+[0,.11,.19 if n==4 else .035]
            line(bodyA,bodyB,'#ceb79b',16);line(bodyB,r['head'],'#ceb79b',11)
            for e in r['ears']:line(*e,'#efbca6',6)
            circle(r['head'],13,'#deb591')
            for a,b in r['eyes']:line(a,b,'#e5f8f1',4);circle(b,2,'#23394b')
            d.text((col*cell+5,row*190+6),f'{n} legs | t={tick/120:.2f}',fill='#d6e6e4')
            d.text((col*cell+5,row*190+170),f'eye {math.degrees(r["eyeYaw"]):+.0f}  head {math.degrees(r["neckYaw"]):+.0f}',fill='#93c8cd')
    im.save(out/'poses.webp',lossless=True)

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);poses={};res={}
    for n in [2,4]:
        src,events=simulate(n);paint=apply(src,n);untouched=apply(src,n,False);assert all(a['feet']==b['feet'] and a['support']==b['support'] for a,b in zip(paint,untouched));poses[n]=paint
        for rate in [30,60,120]:
            other,e=simulate(n,rate=rate,omit=True);assert apply(other,n)==paint and e==events
        m=measure_upper(paint,apply(src,n,touch=False));assert m['eyeHalfTicks']<m['headHalfTicks'] and LIMIT-.01<m['headAtLimit']<=LIMIT and m['leftEarTouchChange']>.1 and abs(m['rightEarTouchChange'])<.01
        res[n]=dict(**m,worldContact=measure(src),numberOfTicks=len(paint),omittedPresentationRates=[30,60,120],contactEventDigest=hashlib.sha256(repr(events).encode()).hexdigest())
    result=dict(source='Two original articulated visual rigs. Feet retain CPG support; constrained head/eye and ear/tail are non-owning upper-layer channels. No dynamic balance controller.',models=res)
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    with (out/'response.csv').open('w',newline='') as f:
        wr=csv.writer(f,lineterminator='\n');wr.writerow(['tick','goal_yaw','eye_yaw','neck_yaw','left_ear_local','right_ear_local'])
        for r in poses[4]:wr.writerow([r['tick'],*[round(r[k],7) for k in ['goal','eyeYaw','neckYaw','earL','earR']]])
    layout(poses,out);return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();print(json.dumps(run(a.out),indent=2))
