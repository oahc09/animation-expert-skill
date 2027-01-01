"""Two proportional 3D rigs, analytical contacts and an orthographic tracking camera."""
import math
import numpy as np
from PIL import ImageDraw,ImageFont,Image,ImageFilter
from tools.scene_art import Geometry,oval
from tools.polish import smooth

sin,cos,tau=math.sin,math.cos,math.tau


def turn(a):
    return np.array([[cos(a),0,sin(a)],[0,1,0],[-sin(a),0,cos(a)]])


def pitch(a):
    return np.array([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]])


def unit(a):
    return a/np.linalg.norm(a)


def knee(hip,foot,length):
    delta=foot-hip
    axis=unit(delta)
    pole=unit(np.array([0,0,1.])-axis*axis[2])
    radius2=length**2-delta@delta/4
    if radius2<0:
        raise ValueError('unreachable foot target')
    return (hip+foot)/2+pole*math.sqrt(radius2)


def sample(clock,run,scale):
    stride=1.08*scale
    z=clock*stride
    theta=tau*clock
    duty=.58-.21*run
    sway=-.048*scale*sin(theta)*(1-.55*run)
    # Walking vaults over the stance leg. Running compresses it at mid-stance.
    height=scale*(.887-.046*run-.032*(1-run)*cos(2*theta-.42)
                  -.075*run*cos(2*theta-tau*duty))
    pelvis=np.array([sway,height+.062,0])
    yaw=-.12*cos(theta)
    legs=[]
    for sign in (-1,1):
        shift=0 if sign<0 else .5
        cycle=math.floor(clock-shift)
        phase=clock-shift-cycle
        # Target is fixed in world space from heel strike to toe off.
        u=max(0,(phase-duty)/(1-duty))
        swing=sin(math.pi*u)**2
        ankle=(cycle+shift+.25+smooth(u))*stride
        rise=(.13+.13*run)*scale*swing*(1+.26*cos(math.pi*u))
        roll=(.38+.37*run)*sin(tau*u)*swing
        floor=.061*abs(cos(roll))+.161*abs(sin(roll))
        foot=np.array([.15*sign,floor+rise,ankle-z])
        hip=pelvis+turn(yaw)@np.array([.15*sign,0.,0.])
        joint=knee(hip,foot,.5*scale)
        legs.append(dict(hip=hip.tolist(),knee=joint.tolist(),foot=foot.tolist(),roll=roll,
                         stance=phase<=duty,anchor=ankle,cycle=cycle,clearance=rise,phase=phase))
    return dict(scale=scale,z=z,pelvis=pelvis.tolist(),yaw=yaw,legs=legs)


def measure(poses):
    """Measure rendered ankle coordinates in world space, independently of stored anchors."""
    results=[]
    for index in range(2):
        planted={}
        slip=length_error=penetration=0.
        airborne=0
        for pose in poses:
            rig=pose['rigs'][index]
            airborne+=not any(leg['stance'] for leg in rig['legs'])
            for side,leg in enumerate(rig['legs']):
                for end in ('hip','foot'):
                    length_error=max(length_error,abs(math.dist(leg[end],leg['knee'])-.5*rig['scale']))
                x,y,z=leg['foot']
                roll=leg['roll']
                lowest=min(y+v*cos(roll)-w*sin(roll) for v in (-.061,.061) for w in (-.161,.161))
                penetration=max(penetration,-lowest)
                if leg['stance']:
                    point=(x,y,z+rig['z'])
                    first=planted.setdefault((side,leg['cycle']),point)
                    slip=max(slip,math.dist(point,first))
        results.append(dict(scale=poses[0]['rigs'][index]['scale'],supportIntervals=len(planted),
                            airborneFrames=airborne,slipM=slip,lengthErrorM=length_error,penetrationM=penetration))
    return results


def track(rows):
    switch,=[int(r['atUs'])/1e6 for r in rows if 'run' in r['events']]
    poses=[]
    for f in rows:
        t=int(f['atUs'])/1e6
        # Integrate a smooth cadence ramp, 1 to 2 cycles/second, without resetting phase.
        u=min(1,max(0,(t-switch+.2)/.4))
        clock=t+.4*(u**3-.5*u**4)+max(0,t-switch-.2)
        run=smooth(u)
        poses.append(dict(atUs=f['atUs'],events=f['events'],clock=clock,run=run,
                          rigs=[sample(clock,run,s) for s in (1.,1.2)]))
    return poses


CORNERS=np.array([[1 if i & 1<<j else -1 for j in range(3)] for i in range(8)])
FACES=((0,1,3,2),(4,5,7,6),(0,1,5,4),(2,3,7,6),(0,2,6,4),(1,3,7,5))


def robot(im,rig,p,cx,accent):
    geo=Geometry(im,(cx,626),264,turn(.92))
    shadow=Image.new('L',im.size)
    sd=ImageDraw.Draw(shadow)
    def project(pt):
        a,b,_=geo.view@pt
        return cx+264*a,626-264*b
    def block(center,rot,size,color):
        verts=(CORNERS*np.array(size)*.5)@rot.T+center
        for ids in FACES:
            pts=verts[list(ids)]
            geo.face(pts,color)
            sd.polygon([project([x+.95*y,0,z-.19*y]) for x,y,z in pts],fill=124)
    def limb(a,b,width,color):
        axis=unit(a-b)
        front=unit(np.cross([1.,0,0],axis))
        rot=np.column_stack((np.cross(axis,front),axis,front))
        block((a+b)/2,rot,(width,np.linalg.norm(a-b),width),color)
    dark,white,metal='#263954','#f0f5ee','#54718c'
    pelvis=np.array(rig['pelvis'])
    theta=tau*p['clock']
    run=p['run']
    hips=turn(rig['yaw'])
    body=turn(-rig['yaw']*1.45)@pitch(.075+.17*run)
    torso=pelvis+body@[0,.275,0]
    head=torso+body@[0,.39,0]
    gaze=turn(-rig['yaw']*.48-.11)@pitch(.015+.04*run)
    block(pelvis,hips,(.43,.175,.26),dark)
    block(pelvis+body@[0,.094,0],body,(.32,.10,.25),metal)
    block(torso,body,(.44,.33,.29),white)
    block(torso+body@[0,.035,.15],body,(.32,.11,.018),accent)
    block(torso+body@[0,-.065,.15],body,(.09,.027,.016),dark)
    block(head,gaze,(.43,.34,.39),accent)
    block(head+gaze@[0,.005,.196],gaze,(.36,.185,.045),dark)
    contacts=[]
    for i,leg in enumerate(rig['legs']):
        sign=2*i-1
        block(head+gaze@[sign*.08,.018,.22],gaze,(.036,.075,.018),'#c6fff4')
        block(head+gaze@[sign*.22,0,0],gaze,(.033,.15,.145),white)
        hip,k,foot=[np.array(leg[n]) for n in ('hip','knee','foot')]
        limb(hip,k,.159,dark)
        limb(k,foot,.17,white)
        block(k,np.eye(3),(.184,.145,.18),metal)
        shoe=pitch(leg['roll'])
        block(foot,shoe,(.2,.122,.321),accent)
        block(foot+shoe@[0,-.0455,0],shoe,(.205,.031,.322),dark)
        contacts.append((project([foot[0],0,foot[2]]),leg['clearance'],leg['phase']))
        shoulder=torso+body@[sign*.304,.087,0]
        arm=sign*(.49+.22*run)*cos(theta-.16)
        # The right hand retains the timed wave, blending back to opposing arm swing.
        t=int(p['atUs'])/1e6
        wave=smooth((t-.4)/.3)*smooth((3.5-t)/.3) if sign==1 else 0
        elbow=shoulder+.28*unit(np.array([sign*(.13+wave),-.99+.98*wave,arm*(1-wave)+.48*wave]))
        bend=.38+.72*run
        hand=elbow+.26*unit(np.array([sign*(.1+.33*wave*sin(14*t)),(wave-1)*cos(bend+arm)+wave,
                                        (1-wave)*sin(bend+arm)+.53*wave]))
        limb(shoulder,elbow,.15,accent)
        limb(elbow,hand,.128,white)
        block(hand,body,(.15,.14,.15),dark)
    im.paste((4,13,32),(0,0,*im.size),shadow.filter(ImageFilter.GaussianBlur(6)))
    d=ImageDraw.Draw(im,'RGBA')
    for (x,y),height,phase in contacts:
        if phase<.27:
            u=phase/.27
            r=32+65*u
            color=tuple(bytes.fromhex(accent[1:]))+(int(148*(1-u)),)
            d.ellipse((x-r,y-.19*r,x+r,y+.19*r),outline=color,width=2)
        for r in range(5,0,-1):
            oval(d,x,y,27+5*r,4+2*r,(3,12,25,int(61*math.exp(-15*height))))
    geo.finish()


def draw(bg,p):
    im=bg.copy()
    d=ImageDraw.Draw(im,'RGBA')
    for y in range(538,800):
        u=(y-538)/262
        d.line((0,y,1200,y),fill=(int(44-30*u),int(78-50*u),int(101-56*u)))
    for i,rig in enumerate(p['rigs']):
        x=301+i*598
        accent=['#ff964f','#47daca'][i]
        # Markers use the same ground-space projection as the support foot.
        view=pitch(.19)@turn(.92)
        for n in range(-4,5):
            for s in (-1,1):
                a,b,_=view@[s*.46,0,(n-p['clock']%1)*1.08*rig['scale']]
                if abs(a)<1.04:
                    oval(d,x+264*a,626-264*b,6,2,accent)
        for j in range(6,0,-1):
            oval(d,x,628,235+j*7,41+j*6,(85,154,184,9))
        robot(im,rig,p,x,accent)
        d.text((x,735),('STANDARD','LONG LEG   /   1.2x')[i],font=ImageFont.load_default(size=22),
               fill=accent,anchor='mm')
    return im
