"""Inertialize complete local TRS poses. Angular velocities are spatial, expressed in each parent frame."""
import numpy as np
from scipy.spatial.transform import Rotation


def skew(a):
    m=np.zeros((len(a),3,3));x,y,z=a.T
    m[:,0,1],m[:,1,0]=-z,z;m[:,0,2],m[:,2,0]=y,-y;m[:,1,2],m[:,2,1]=-x,x
    return m


def left_jacobian(r):
    """SO(3) differential: angular velocity of exp(r) = J_l(r) r'."""
    t2=(r*r).sum(1);small=t2<1e-6;u=t2[~small]**.5
    a=np.empty_like(t2);b=a.copy();a[small]=.5-t2[small]/24+t2[small]**2/720
    b[small]=1/6-t2[small]/120+t2[small]**2/5040
    a[~small]=(1-np.cos(u))/u**2;b[~small]=(u-np.sin(u))/u**3
    k=skew(r)
    return np.eye(3)[None]+a[:,None,None]*k+b[:,None,None]*(k@k)


def delta(a,b,dt):
    if not np.isfinite(dt) or dt<=0:raise ValueError('positive observation interval required')
    return ((b[0]-a[0])/dt,(Rotation.from_quat(b[1])*Rotation.from_quat(a[1]).inv()).as_rotvec()/dt,(b[2]-a[2])/dt)


class Transition:
    """Target is sampled LIVE at elapsed time. Capture the *displayed* previous state, even during another transition."""
    def __init__(self,source,sv,target,tv,settle=.28):
        if not np.isfinite(settle) or settle<=0:raise ValueError('positive response duration required')
        self.source=source;self.w=4.744/settle;self.settle=settle # 95% step response, not finite duration.
        self.x=source[0]-target[0];self.v=sv[0]-tv[0];self.s=source[2]-target[2];self.ds=sv[2]-tv[2]
        error=Rotation.from_quat(source[1])*Rotation.from_quat(target[1]).inv()
        self.r=error.as_rotvec()
        self.dr=np.linalg.solve(left_jacobian(self.r), (sv[1]-error.apply(tv[1]))[...,None])[...,0]

    def evaluate(self,t,target):
        if not np.isfinite(t) or t<0:raise ValueError('nonnegative elapsed time required')
        p,q,s=target
        def decay(x,v):return (x+(v+self.w*x)*t)*np.exp(-self.w*t)
        return p+decay(self.x,self.v),(Rotation.from_rotvec(decay(self.r,self.dr))*Rotation.from_quat(q)).as_quat(),s+decay(self.s,self.ds)
