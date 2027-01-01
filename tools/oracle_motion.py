"""Analytical scene references for seed 42. No playback, renderer or output imports."""
import cmath
import json
from math import ceil, cos, exp, pi, sin, sqrt, tau
from pathlib import Path

import numpy as np


def packet(i,local,frame,events,generation=1):
    return dict(atUs=str(ceil(i*1e6/30)),logicalUs=str(local),frame=frame,events=events,
                generation=generation,uploadedGeneration=generation,dispose='keep',joints={})


def wind_profile(mixed):
    # Input changes only every 12 physics ticks. The dead zone is hysteretic.
    targets=np.zeros(841)
    events={}
    active=False
    for j in (range(67) if mixed else range(30,39)):
        value=sin(j/6.5) if mixed else .88
        enabled=abs(value)>=(.08 if active else .12)
        if enabled!=active:
            events[j*12]=['%d:%s'%(j*100000,'wind' if enabled else 'calm')]
        active=enabled
        targets[j*12:]=value if active else 0.
    if not mixed:
        targets[516:]=0
        events[516]=['4300000:return']
    for k in (240,600):
        events.setdefault(k,[]).append(str(k*1000000//120)+':blink')
    # Convolve sampled input changes with two independent unit step responses.
    t=np.arange(len(targets))/120
    changes=np.diff(targets,prepend=0)
    wind=np.convolve(changes,1-np.exp(-12*(t+1/120)))[:len(t)]
    decay=10*(t+1/120)
    head=.35*np.convolve(np.diff(wind,prepend=0),1-(1+decay)*np.exp(-decay))[:len(t)]
    return wind,head,events


def ear_displacement(wind):
    # Zero-compliance 5-link chain. Verlet displacements and midpoint projections
    # avoid sharing the runtime's velocity or Lagrange multiplier implementation.
    current=[-.1j*i for i in range(6)]
    previous=current[:]
    result=[0.]
    for force in wind[1:]:
        old=current
        gravity=complex(8*force,-9.81)/14400
        current=[0j]+[p+(p-q)*exp(-1.5/120)+gravity for p,q in zip(old[1:],previous[1:])]
        previous=old
        for _ in range(16):
            current[1]=.1*current[1]/abs(current[1])
            for k in range(1,5):
                center=(current[k]+current[k+1])/2
                direction=current[k+1]-current[k]
                radius=.05*direction/abs(direction)
                current[k],current[k+1]=center-radius,center+radius
        result.append(current[-1].real)
    return result


def lamb_pose(bones,us,head,wind,ear):
    # Complex rotations in the XY plane, angles accumulated along the parent path.
    jump=min(1,max(0,(us-5000000)/1e6))
    fade=min(1,10*jump)
    half=-.09*sin(tau*jump)
    tilt=2*cmath.phase((1-fade)+fade*cmath.exp(1j*half))
    angles=dict(body=tilt,head=-.48*head,earL=.12+1.2*ear,earR=-.12+1.2*ear,scarf=.07*wind)
    local=dict(body=.28j*fade*sin(pi*jump),head=.02j*sin(pi*us/1e6))
    world={None:(0j,0.)}
    joints={}
    for bone in bones:
        name=bone['id']
        parent,angle=world[bone.get('parent')]
        offset=complex(bone.get('x',0),bone.get('y',0))+local.get(name,0)
        p=parent+cmath.rect(1,angle)*offset
        angle+=angles.get(name,0)
        world[name]=(p,angle)
        joints[name]=dict(p=[p.real,p.imag,0],q=[0,0,sin(angle/2),cos(angle/2)])
    points={}
    for key in ('tipL','tipR','footL','footR','nose'):
        pos=world[key][0]
        points[key]=[372.48+301.824*pos.real,824.64-301.824*(pos.imag+.6)]
    return joints,points


def sheep_frames(mixed):
    bones=json.loads(Path('cases/lamb.json').read_text('utf8'))['bones']
    wind,head,signals=wind_profile(mixed)
    tip=ear_displacement(wind)
    rng=np.random.RandomState(42)
    seeds=rng.randint(0,2**32,size=(12,2),dtype=np.uint32)/2**32
    previous=0
    for i in range(211):
        index=i if not mixed or i<45 else max(45,i-15)
        us=ceil(index*1e6/30)
        k=index*4
        events=[]
        if mixed:
            events={45:['pause'],60:['resume'],105:['trim'],150:['recreate']}.get(i,[])
        for tick in range(previous+1,k+1):
            events.extend(signals.get(tick,()))
        previous=k
        events.extend({120:['outfit'],150:['touch'],180:['settle']}.get(index,()))
        blink=int(60<=index%90<=63)
        generation=1+int(mixed and i>=105)+int(mixed and i>=150)
        row=packet(i,us,index%60 if mixed else blink,events,generation)
        frac=(us*120-k*1000000)/1e6
        ear=tip[max(0,k-1)]*(1-frac)+frac*tip[k]
        joints,points=lamb_pose(bones,us,head[k],wind[k],ear)
        if mixed:
            x=.82+.06*sin(us/400000)
            y=.64+.08*sin(us/300000)
            a=us/1200000
            joints['crystal']=dict(p=[x,y,0],q=[sin(a)*sin(.1),sin(a)*cos(.1),cos(a)*sin(.1),cos(a)*cos(.1)])
            points['crystal']=[768*(.49+.45*x),960*(.56-.48*y)]
            angle=index*pi/30
            points['comet']=[round(384+268.8*cos(angle)),round(278.4+115.2*sin(angle))]
        row.update(joints=joints,keypoints=points,phaseUs=str(us%2000000),wind=wind[k],
                   particles=[[(x+.15*us/1e6+.2*wind[k])%1,y] for x,y in seeds],
                   state='tap' if 150<=index<180 else 'idle',eye=blink,mask=[1,1,1],
                   slots=['boots','cream','mint' if index>=120 else 'coral','ears','smile','eyes'])
        yield row


def root_path(seconds,scale):
    # Complex plane z + ix. Sum a geometric series of whole stride displacements.
    n=int(seconds//1)
    direction=cmath.rect(1,.30*n)
    total=(direction-1)/(cmath.rect(1,.30)-1)+(seconds-n)*direction
    return .64*scale*total,cmath.rect(1,.30*seconds)


def foot_goal(seconds,scale,right,running):
    side=.15 if right else -.15
    phase=(seconds+(.5 if right else 0))%1
    def contact(time):
        p,q=root_path(time,scale)
        return p+1j*side*q
    mid=seconds-phase+.25
    u=max(0,2*phase-1)
    world=contact(mid)+(contact(mid+1)-contact(mid))*u*u*(3-2*u)
    origin,heading=root_path(seconds,scale)
    local=(world-origin)/heading
    return np.array([local.imag,(.24 if running else .13)*sin(pi*u),local.real])


def rotation_x(a):
    return np.array([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]])


def rotation_z(a):
    return np.array([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]])


def aim(matrix,direction):
    # Minimal swing applied in model space using Rodrigues' formula.
    src=-matrix[:,1]
    dst=direction/np.linalg.norm(direction)
    a,b,c=np.cross(src,dst)
    skew=np.array([[0,-c,b],[c,0,-a],[-b,a,0]])
    return (np.eye(3)+skew+skew@skew/(1+src@dst))@matrix


def joint(point,matrix=None):
    q=[0.,0.,0.,1.]
    if matrix is not None:
        # Dominant eigenvector of Davenport's symmetric matrix in xyzw order.
        trace=np.trace(matrix)
        k=np.zeros((4,4))
        k[:3,:3]=matrix+matrix.T-np.eye(3)*trace
        k[3,3]=trace
        k[3,:3]=k[:3,3]=(matrix-matrix.T)[[2,0,1],[1,2,0]]
        q=np.linalg.eigh(k)[1][:,-1].tolist()
    return dict(p=list(point),q=q)


def stride_angles(seconds,right):
    # The original clip has 32 equal angular intervals. Interpolate radians,
    # independent of compression, quaternion sampling and playback caches.
    def at(index):
        angle=pi*(index/16+int(right))
        return np.array([-.22-.42*cos(angle),.38+.68*max(0,sin(angle)),.44*cos(angle)])
    f=32*(seconds%1)
    i=int(f)
    return at(i)+(at(i+1)-at(i))*(f-i)


def limbs(joints,prefix,seconds,scale,t,running,angles):
    height=.87*scale+(.055 if running else .025)*(1-cos(2*tau*seconds))
    joints[prefix+'pelvis']=joint([0,height,0])
    joints[prefix+'torso']=joint([0,height+.28,0])
    joints[prefix+'head']=joint([0,height+.61,0])
    for right in (False,True):
        name=prefix+('R' if right else 'L')
        sign=1 if right else -1
        hip=np.array([sign*.15,height,0])
        foot=foot_goal(seconds,scale,right,running)
        chord=foot-hip
        # Equal-length leg segments meet on the perpendicular bisector.
        axis=np.cross(np.cross(chord,[0,0,1]),chord)
        sagitta=sqrt(max(0,scale**2-chord@chord))/2
        knee=(hip+foot)/2+sagitta*axis/np.linalg.norm(axis)
        thigh,bend,swing=angles(seconds,right)
        upper=aim(rotation_x(thigh),knee-hip)
        lower=aim(upper@rotation_x(bend),foot-knee)
        joints[name+'Hip']=joint(hip,upper)
        joints[name+'Knee']=joint(knee,lower)
        joints[name+'Foot']=joint(foot,lower)
        amount=max(0,min(1,(t-.4)/.3,(3.5-t)/.3)) if right else 0
        shoulder=np.array([sign*.3,height+.40,0])
        arm=rotation_x(swing)@rotation_z(1.32*amount)
        forearm=arm@rotation_z((1.36+.4*sin(tau*t/.45))*amount)
        elbow=shoulder-.28*arm[:,1]
        joints[name+'Shoulder']=joint(shoulder,arm)
        joints[name+'Elbow']=joint(elbow,forearm)
        joints[name+'Hand']=joint(elbow-.26*forearm[:,1],forearm)


def biped_frames(angles=stride_angles):
    marks=iter(range(250000,6000000,500000))
    next_step=next(marks)
    for i in range(121):
        us=ceil(i*1e6/30)
        clock=us+max(0,us-2000000)
        events=[]
        while next_step<=clock:
            events.append('step:'+str(next_step))
            next_step=next(marks,10**9)
        events.extend({30:['bake'],60:['run']}.get(i,()))
        row=packet(i,us,i%60,events)
        running=i>=60
        row.update(mask=[0,1,1],phaseUs=str(clock%1000000),baked=30<=i<60,
                   lock=True,state='run' if running else 'walk',roots={})
        for prefix,scale in [('base.',1.),('long.',1.2)]:
            seconds=clock/1e6
            p,_=root_path(seconds,scale)
            row['roots'][prefix]=dict(p=[p.imag,0,p.real],q=[0,sin(.15*seconds),0,cos(.15*seconds)])
            limbs(row['joints'],prefix,seconds,scale,us/1e6,running,angles)
        yield row
