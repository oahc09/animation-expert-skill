"""Case L: independently projected perspective camera plus two original articulated actors.
A reduced motorized torso is deliberately not a commercial full-body ragdoll.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw

def unit(v,backup=(1.,0,0)):
    n=np.linalg.norm(v);return np.array(backup,float) if n<1e-10 else np.array(v,float)/n
def delta(a,b,period,previous=1):
    d=(b-a+period*.5)%period-period*.5
    return math.copysign(abs(d),previous or 1) if abs(abs(d)-period*.5)<1e-12 else d
class ClosedRail:
    def __init__(self,rx=3.,rz=2.4):
        self.generation=0;self.rebuild(rx,rz)
    def rebuild(self,rx,rz):
        if min(rx,rz)<.01:raise ValueError('nondegenerate rail required')
        self.rx,self.rz=rx,rz;self.u=np.linspace(0,2*math.pi,2049);p=np.array([self.pos(u) for u in self.u])
        self.arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];self.generation+=1
    def pos(self,u):return np.array([self.rx*math.cos(u),.35*math.sin(u*2)+.75,self.rz*math.sin(u)])
    def at(self,q):return self.pos(float(np.interp((q%1)*self.arc[-1],self.arc,self.u)))
def basis(eye,look,oldright):
    z=unit(look-eye,(0,0,1));right=np.cross(z,[0,1,0])
    if np.linalg.norm(right)<1e-7:right=oldright-z*np.dot(oldright,z)
    if np.linalg.norm(right)<1e-7:right=np.cross(z,[0,0,1])
    x=unit(right);y=unit(np.cross(x,z));return np.array([x,y,z])
def segment_box(a,b,lo,hi):
    # Parametric slabs; nearest entering intersection on finite camera boom.
    t0,t1=0.,1.;d=b-a
    for v in range(3):
        if abs(d[v])<1e-12:
            if a[v]<lo[v] or a[v]>hi[v]:return None
        else:
            x=(lo[v]-a[v])/d[v];y=(hi[v]-a[v])/d[v]
            t0=max(t0,min(x,y));t1=min(t1,max(x,y))
            if t0>t1:return None
    return t0
def limb(root,goal,pole,L1,L2):
    v=goal-root;d=float(np.linalg.norm(v));a=unit(v);reach=min(max(d,abs(L1-L2)+1e-8),L1+L2-1e-8)
    bend=pole-a*np.dot(pole,a)
    if np.linalg.norm(bend)<1e-8:bend=np.cross(a,[0,0,1])
    x=(L1*L1-L2*L2+reach*reach)/(2*reach);joint=root+x*a+math.sqrt(max(0,L1*L1-x*x))*unit(bend)
    return joint,root+reach*a,abs(d-reach)
def route(s):
    return np.array([.65*math.sin(.85*s),0.,s])
def frame(s):
    forward=unit([.65*.85*math.cos(.85*s),0,1.]);return unit(np.cross([0,1,0],forward)),forward
class Actor:
    def __init__(self,scale,lane):
        self.k=scale;self.lane=lane;self.plants=[None,None];self.ends=[None,None];self.goals=[None,None]
        self.old=[False,False];self.contacts=[0,0];self.pitch=0.;self.w=0.;self.prev=None;self.lastroot=None;self.rootSum=np.zeros(3)
    def solve(self,t,s,n,speed):
        k=self.k;r,f=frame(s);up=np.array([0.,1,0]);center=route(s)+r*self.lane
        if self.lastroot is not None:self.rootSum+=center-self.lastroot
        else:self.origin=center.copy()
        self.lastroot=center.copy()
        # Locally actuated hinge; gravity and damped motor capped before semi-implicit integration.
        ref=1.10 if 2.0<=t<2.6 else 0.
        torque=float(np.clip(47*(ref-self.pitch)-10*self.w,-14,14));self.w+=torque/120.;self.pitch+=self.w/120.
        pitch=min(max(self.pitch,0.),1.25)
        pelvis=center+up*((.90-.37*math.sin(pitch))*k)
        joints={};locked=[];res=[];lengthErrors=[];stanceMeta=[]
        for j,side in enumerate([-1,1]):
            u=(s*1.30+j*.5)%1;contact=u<.60
            target=center+side*r*.15*k
            if self.plants[j] is None:self.plants[j]=target.copy();self.ends[j]=target.copy();self.goals[j]=target.copy()
            if contact and not self.old[j]:
                self.contacts[j]+=1;self.plants[j]=self.goals[j].copy()
            if not contact and self.old[j]:
                self.ends[j]=self.plants[j].copy();future=s+.24;rr,ff=frame(future)
                self.goals[j]=route(future)+rr*(self.lane+side*.15*k)+ff*.12*k
            if contact:goal=self.plants[j].copy()
            else:
                a=(u-.60)/.40;h=a*a*(3-2*a);goal=self.ends[j]*(1-h)+self.goals[j]*h;goal[1]+=.12*k*math.sin(math.pi*a)**2
            goal[1]+=.055*k;locked.append(goal);self.old[j]=contact;stanceMeta.append(self.contacts[j] if contact else None)
        # Correct a single shared pelvis height, not each ankle separately.
        for side,goal in zip([-1,1],locked):
            horizontal=pelvis+side*r*.15*k-goal;horizontal[1]=0
            available=(1.0*k)**2-np.dot(horizontal,horizontal)
            if available>0:pelvis[1]=min(pelvis[1],goal[1]+math.sqrt(available)-.001*k)
        spine=up*math.cos(pitch)+f*math.sin(pitch);shoulder=pelvis+spine*.46*k
        joints['hip']=pelvis;joints['chest']=shoulder;joints['head']=shoulder+spine*.17*k
        for j,side in enumerate([-1,1]):
            hip=pelvis+side*r*.15*k;goal=locked[j]
            knee,foot,er=limb(hip,goal,f,.5*k,.5*k);res.append(er)
            arm=shoulder+side*r*.20*k
            target=arm+side*r*.10*k+(.28+.20*math.sin(3*t))*k*f+(.11*math.sin(3*t)-.15)*k*up
            if 3.2<t<4.2 and side==1:target+=f*(.64*k*math.sin(math.pi*(t-3.2))**2) # smooth unreachable reach probe
            elbow,wrist,wr=limb(arm,target,-f,.24*k,.23*k);res.append(wr)
            joints.update({f'hip{j}':hip,f'knee{j}':knee,f'foot{j}':foot,f'arm{j}':arm,f'elbow{j}':elbow,f'hand{j}':wrist})
            lengthErrors.extend([abs(np.linalg.norm(hip-knee)-.5*k),abs(np.linalg.norm(knee-foot)-.5*k)])
        jump=0. if self.prev is None else max(np.linalg.norm(v-self.prev[key]) for key,v in joints.items())
        self.prev=joints
        return joints,stanceMeta,dict(legResidual=max(res[::2]),armResidual=max(res[1::2]),lengthError=max(lengthErrors),jointStep=float(jump),
            pitch=self.pitch,rootError=float(np.linalg.norm(self.rootSum-(center-self.origin))))
def project(p,eye,axes,fov):
    d=axes@(p-eye)
    if d[2]<=0:raise ValueError('behind')
    return np.array([.5+d[0]/(2*d[2]*math.tan(fov/2)*16/9),.5-d[1]/(2*d[2]*math.tan(fov/2))])
def scene(cases,eye,axes,fov):
    W,H=448,252;im=Image.new('RGB',(W,H),'#15293d');d=ImageDraw.Draw(im)
    def pp(p):return tuple((project(p,eye,axes,fov)*[W,H]).astype(int))
    for z in np.arange(-.5,5,.3):
        for x in np.arange(-1,1.2,.4):
            try:
                q=pp(np.array([x,0,z]));d.ellipse((q[0]-1,q[1]-1,q[0]+1,q[1]+1),fill='#476778')
            except ValueError:pass
    for bones,color in zip(cases,['#ecc28d','#68dbc7']):
        chain=[('hip','chest'),('chest','head')]
        for j in ['0','1']:chain.extend([('hip','hip'+j),('hip'+j,'knee'+j),('knee'+j,'foot'+j),('chest','arm'+j),('arm'+j,'elbow'+j),('elbow'+j,'hand'+j)])
        for a,b in chain:d.line([pp(bones[a]),pp(bones[b])],fill=color,width=4 if a in ['hip','chest'] else 3)
        x,y=pp(bones['head']);d.ellipse((x-6,y-6,x+6,y+6),fill=color)
    return im
def run(out):
    out.mkdir(parents=True,exist_ok=True);rail=ClosedRail();sample=np.array([rail.at(i/720) for i in range(721)])
    steps=np.linalg.norm(np.diff(sample,axis=0),axis=1);relative=float(np.max(np.abs(steps/steps.mean()-1)));assert relative<.01
    assert abs(delta(.98,.02,1)-.04)<1e-12 and abs(delta(.02,.98,1)+.04)<1e-12 and delta(0,.5,1,-1)==-.5
    probe=rail.at(.25);rail.rebuild(3,2.5);assert np.linalg.norm(probe-rail.at(.25))>.05
    actors=[Actor(.88,-.32),Actor(1.12,.32)];plants={};slip=0.;screenMin=np.ones(2);screenMax=np.zeros(2)
    lo=np.array([1.9,-.05,-.65]);hi=np.array([2.25,2.8,1.85]);pad=.10
    armmax=legmax=boneError=pitchPeak=jump=rootError=0.;hits=0;minClear=1e9;hists=[];shots=[]
    oldright=np.array([1,0,0]);oldEye=None;boom=1.;s=0.;trace=[];atCut=None
    for tick in range(601):
        t=tick/120.;speed=.78 if t<1.6 else max(0.,.78*(1-(t-1.6)/.28)) if t<2 else 0. if t<2.9 else min(.85,(t-2.9)*1.3)
        s+=speed/120;cases=[]
        for j,a in enumerate(actors):
            bones,contact,m=a.solve(t,s,tick,speed);cases.append(bones)
            for i,token in enumerate(contact):
                if token is not None:
                    key=(j,i,token);p=bones['foot'+str(i)];base=plants.setdefault(key,p.copy());slip=max(slip,float(np.linalg.norm(p-base)))
            armmax=max(armmax,m['armResidual']);legmax=max(legmax,m['legResidual']);boneError=max(boneError,m['lengthError'])
            pitchPeak=max(pitchPeak,m['pitch']);jump=max(jump,m['jointStep']);rootError=max(rootError,m['rootError'])
        cloud=np.array([p for bones in cases for p in bones.values()]);focus=(cloud.min(axis=0)+cloud.max(axis=0))*.5;cut=tick==350
        off=rail.at(.98+t*.11+(.38 if tick>=350 else 0.));nominal=focus+off
        enter=segment_box(focus,nominal,lo-pad,hi+pad);limit=1. if enter is None else max(.03,enter-.02)
        if enter is not None:hits+=1
        boom=min(limit,1. if cut else boom+(1-boom)*(1-math.exp(-1/120/.22)))
        eye=focus+off*boom;closest=np.clip(eye,lo,hi);clear=float(np.linalg.norm(eye-closest));minClear=min(minClear,clear)
        axes=basis(eye,focus,oldright);oldright=axes[0]
        # Fit both *whole* actors, not just the heads/hips. Respect a real upper FOV bound.
        rel=(axes@(cloud-eye).T).T
        if np.any(rel[:,2]<=.1):raise AssertionError('framing impossible')
        required=2*math.atan(max(float(np.max(np.abs(rel[:,1])/rel[:,2])),float(np.max(np.abs(rel[:,0])/rel[:,2]))/(16/9))/.80)
        fov=min(math.radians(92),max(math.radians(58),required));speedHistory=0. if oldEye is None or cut else float(np.linalg.norm(eye-oldEye)*120)
        if cut:atCut=speedHistory
        oldEye=eye.copy()
        # Project ALL joint markers back to normalized screen coordinates.
        for b in cases:
            for key in b:
                uv=project(b[key],eye,axes,fov);screenMin=np.minimum(screenMin,uv);screenMax=np.maximum(screenMax,uv)
        if tick in (0,175,285,350,500,600):shots.append(scene(cases,eye,axes,fov))
        trace.append([tick,t,s,float(eye[0]),float(eye[1]),float(eye[2]),boom,clear,speedHistory,int(cut),actors[0].pitch])
    assert .01>slip and rootError<1e-8 and boneError<1e-8 and legmax<.01 and armmax>.12,(slip,legmax,armmax)
    assert pitchPeak>.8 and abs(actors[0].pitch)<.001 and jump<.06,(pitchPeak,actors[0].pitch,jump)
    assert hits>0 and minClear>=pad and atCut==0 and np.all(screenMin>=.09) and np.all(screenMax<=.91),(hits,minClear,screenMin,screenMax)
    a=basis(np.zeros(3),np.array([0,1.,0]),np.array([1,0,0]));assert np.isfinite(a).all() and np.allclose(a@a.T,np.eye(3))
    sheet=Image.new('RGB',(448*3,252*2));[sheet.paste(im,((i%3)*448,(i//3)*252)) for i,im in enumerate(shots)];sheet.save(out/'shots.png')
    with (out/'camera.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['tick','seconds','arcRoot','eyeX','eyeY','eyeZ','boom','wallDistance','historyMetresPerSecond','cut','torsoPitch']);w.writerows(trace)
    report=dict(frameCount=601,scales=[.88,1.12],arcSpeedRelativeError=relative,contactSlipMetres=slip,rootDuplicateError=rootError,
        legResidualMetres=legmax,unreachableArmResidualMetres=armmax,boneLengthErrorMetres=boneError,torsoPeakRadians=pitchPeak,torsoFinal=actors[0].pitch,
        maxJointSingleStepMetres=jump,cameraWallHits=hits,minCameraWallClearanceMetres=minClear,cutVelocityMetresPerSecond=atCut,screenMarkers='all articulated joints on both figures',
        normalizedSafeBox=[screenMin.tolist(),screenMax.tolist()],limits='Two analytic legs+arms and one bounded motor hinge, not full 3D dynamic ragdoll or general full-body IK.')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);run(p.parse_args().out)
