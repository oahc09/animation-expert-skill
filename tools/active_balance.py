"""Sagittal double-support feedback and anchored chest-tissue approximation for original rigs."""
import math
import numpy as np


def ankle_moment(error, velocity, scale, feedback=-1):
    if not all(map(math.isfinite,(error,velocity,scale))) or scale <= 0 or feedback not in (-1,0,1):
        raise ValueError("finite posture, positive scale and explicit feedback sign required")
    return feedback * (280 * error + 70 * velocity) * scale**2


class SoftPatch:
    """Three chest-local pins and a compliant, inertial tip; a one-way visual attachment, not tissue FEM."""
    def __init__(self, scale=1., volume=True):
        if not math.isfinite(scale) or scale<=0: raise ValueError("invalid scale")
        self.s = scale
        self.volume = volume
        self.local = scale*np.array([[-.045,.092,.145],[.045,.092,.145],[0.,.092,.235],[0.,.145,.175]])
        self.pos = self.vel = self.last = None

    def place(self, translation, rotation, teleport=False):
        b=np.asarray(translation,dtype=float);R=np.asarray(rotation,dtype=float)
        if b.shape!=(3,) or R.shape!=(3,3) or not np.isfinite(b).all() or not np.isfinite(R).all():
            raise ValueError("finite rigid transform required")
        if not np.allclose(R.T@R,np.eye(3),atol=1e-6) or np.linalg.det(R)<=0: raise ValueError("proper rotation required")
        rig=self.local@R.T+b
        if self.pos is None or teleport:
            self.pos=rig[3].copy();self.vel=np.zeros(3);self.last=self.pos.copy()
        return rig

    def advance(self, translation, rotation, dt, impulse=None, teleport=False):
        if not math.isfinite(dt) or dt<0 or dt>1/120+1e-12: raise ValueError("supply bounded physics substeps")
        rig=self.place(translation,rotation,teleport=teleport)
        if dt==0 or teleport:return np.vstack((rig[:3],self.pos))
        if impulse is not None:
            impulse=np.asarray(impulse,dtype=float)
            if impulse.shape!=(3,) or not np.isfinite(impulse).all():raise ValueError("finite impulse required")
            self.vel+=impulse
        old=self.pos.copy();target=rig[3]
        # Semi-implicit critically bounded spring; frame movement affects physical inertia.
        w=2*math.pi*4.5;self.vel=(self.vel+dt*w*w*(target-old))/(1+dt*2*.27*w)
        p=old+dt*self.vel
        normal=np.cross(rig[1]-rig[0],rig[2]-rig[0]);normal/=np.linalg.norm(normal)
        rest_depth=float(np.dot(normal,target-rig[0]))
        if self.volume:
            # XPBD scalar signed-height constraint C=(V-V0)/(area/3); one free unit-mass vertex.
            alpha=1e-5/(dt*dt)
            p-=normal*(np.dot(normal,p-rig[0])-rest_depth)/(1+alpha)
        # Keep the free tip on the authored face's outward side even after excessive impulse.
        signed=float(np.dot(normal,p-rig[0]))/rest_depth
        if signed<.08:p+=normal*(.08-signed)*rest_depth
        self.pos=p;self.vel=(p-old)/dt;self.last=target.copy()
        return np.vstack((rig[:3],p))

    @staticmethod
    def signed_volume(points):
        a,b,c,d=np.asarray(points)
        return float(np.dot(np.cross(b-a,c-a),d-a)/6)
