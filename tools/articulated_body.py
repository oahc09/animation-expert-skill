"""Original Z-up humanoid; no external model assets. Optional research adapter for MuJoCo 3.3.7 / CPU."""
from xml.etree.ElementTree import Element,SubElement,tostring
import math,numpy as np
def xml(scale=1.,build='A',contact_time=.009):
 sc=float(scale);line=lambda v:' '.join(f'{sc*float(x):.9g}' for x in v)
 def make(p,tag,**kw):return SubElement(p,tag,{k:str(v) for k,v in kw.items()})
 def bone(p,name,pos):return make(p,'body',name=name,pos=line(pos))
 def geom(p,a,b,r,color):return make(p,'geom',type='capsule',fromto=line([*a,*b]),size=r*sc,rgba=color)
 def joint(p,name,axis,r):return make(p,'joint',type='hinge',name=name,axis=axis,range=' '.join(str(x) for x in r))
 def site(p,name,loc):return make(p,'site',name=name,pos=line(loc),size=.015*sc)
 R=Element('mujoco',model='original-two-build-actor');make(R,'compiler',angle='radian',inertiafromgeom='true')
 make(R,'option',timestep=1/240,gravity='0 0 -9.81',integrator='implicitfast',iterations=50)
 default=make(R,'default');make(default,'joint',damping=1.2,armature=.02);make(default,'geom',friction='.9 .08 .02',density=850,solref=f'{contact_time} 1',contype=2,conaffinity=1)
 world=make(R,'worldbody');make(world,'light',pos='2 -3 6',dir='-.25 .4 -1');make(world,'geom',name='platform',type='plane',size='4 4 .1',rgba='.19 .28 .28 1',contype=1,conaffinity=2)
 a,b=(.39,.36) if build=='A' else (.43,.32);upper,fore=(.25,.23) if build=='A' else (.22,.27)
 pelvis=bone(world,'pelvis',[0,0,a+b+.065]);make(pelvis,'freejoint',name='base');geom(pelvis,[-.14,0,0],[.14,0,0],.09,'.32 .53 .54 1');site(pelvis,'hips',[0,0,0])
 torso=bone(pelvis,'chest',[0,0,.07]);joint(torso,'spine_pitch','1 0 0',[-.65,.7]);joint(torso,'spine_yaw','0 0 1',[-.7,.7]);geom(torso,[0,0,.02],[0,0,.31],.105,'.32 .7 .61 1');site(torso,'sternum',[0,0,.27])
 head=bone(torso,'head',[0,0,.41]);joint(head,'neck','0 0 1',[-.85,.85]);make(head,'geom',type='sphere',size=.103*sc,rgba='.85 .75 .56 1')
 for side,x in [('L',-1),('R',1)]:
  thigh=bone(pelvis,'thigh'+side,[.108*x,0,0]);joint(thigh,'hip_roll'+side,'0 1 0',[-.6,.6]);joint(thigh,'hip_pitch'+side,'1 0 0',[-1.25,1.25]);geom(thigh,[0,0,0],[0,0,-a],.057,'.42 .61 .65 1')
  shin=bone(thigh,'shin'+side,[0,0,-a]);joint(shin,'knee'+side,'1 0 0',[-1.75,.02]);geom(shin,[0,0,0],[0,0,-b],.045,'.62 .73 .7 1')
  foot=bone(shin,'foot'+side,[0,0,-b]);joint(foot,'ankle'+side,'1 0 0',[-.8,.8]);geom(foot,[0,-.025,-.027],[0,.11,-.027],.036,'.80 .56 .32 1');site(foot,'sole'+side,[0,.045,-.063]);site(foot,'heel'+side,[0,-.025,-.063]);site(foot,'toe'+side,[0,.11,-.063])
  arm=bone(torso,'arm'+side,[.175*x,0,.285]);joint(arm,'shoulder_roll'+side,'0 1 0',[-1.65,1.65]);joint(arm,'shoulder_pitch'+side,'1 0 0',[-2.0,2.0]);geom(arm,[0,0,0],[0,0,-upper],.043,'.42 .71 .68 1')
  lower=bone(arm,'fore'+side,[0,0,-upper]);joint(lower,'elbow'+side,'1 0 0',[-.02,2.0]);geom(lower,[0,0,0],[0,0,-fore],.036,'.86 .73 .57 1');site(lower,'hand'+side,[0,0,-fore])
 return tostring(R,encoding='unicode')

def checked():
 import mujoco as mj
 if mj.__version__!='3.3.7':raise ValueError('use the pinned optional MuJoCo 3.3.7 for this independent host fixture')
 return mj
def ik(m,d,targets,rest):
 """Damped task-space least squares with joint bounds, controlled floating-root translation, fixed root orientation."""
 mj=checked();free=np.r_[0:3,6:m.nv];qaddr=np.r_[0:3,7:m.nq];rest=np.array(rest,copy=True);root=rest[:3]
 lo=np.r_[root- [.30,.45,.33],m.jnt_range[1:,0]];hi=np.r_[root+[.30,.45,.07],m.jnt_range[1:,1]]
 from scipy.optimize import least_squares
 def calc(q,jac):
  d.qpos[qaddr]=q;mj.mj_forward(m,d);terms=[]
  for name,(goal,weight) in targets.items():
   site=m.site(name).id
   if jac:
    JP=np.zeros((3,m.nv));mj.mj_jacSite(m,d,JP,None,site);terms.append(weight*JP[:,free])
   else:terms.append(weight*(d.site_xpos[site]-goal))
  terms.append(.012*(np.eye(len(free)) if jac else q-rest[qaddr]))
  return np.concatenate(terms,axis=0)
 x=np.clip(d.qpos[qaddr],lo+1e-9,hi-1e-9)
 sol=least_squares(lambda q:calc(q,False),x,jac=lambda q:calc(q,True),bounds=(lo,hi),max_nfev=65,ftol=1e-10,xtol=1e-10,gtol=1e-9)
 calc(sol.x,False);return {k:float(np.linalg.norm(d.site_xpos[m.site(k).id]-v[0])) for k,v in targets.items()}

def handoff(m,previous,current,dt):
 if not math.isfinite(dt) or dt<=0:raise ValueError('positive timestep required')
 mj=checked();v=np.zeros(m.nv);mj.mj_differentiatePos(m,v,dt,previous,current);return current.copy(),v
def recovery(m,fallen,target,u,velocity=None):
 """Pose bridge following measured velocities; preserve root quaternion hemisphere and bounded blend."""
 mj=checked();u=float(np.clip(u,0,1));w=u*u*(3-2*u);diff=np.zeros(m.nv);mj.mj_differentiatePos(m,diff,1.,fallen,target)
 step=w*diff
 if velocity is not None:step+=u*(1-u)**2*np.asarray(velocity) # 1-second bridge, derivative from measured physics state
 q=fallen.copy();mj.mj_integratePos(m,q,step,1.);return q
