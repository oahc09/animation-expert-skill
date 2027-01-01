"""Fit an editable hip/knee chain to a SEPARATE observed control; masked keys remain immutable."""
import numpy as np
from scipy.spatial.transform import Rotation
from tools import robot_motion as robot

def normalize(v):
    n=np.linalg.norm(v)
    if n<1e-10:raise ValueError('ambiguous direction: retain authored pose or supply pole')
    return v/n

def swing(x,y):
    x,y=normalize(x),normalize(y);cr=np.cross(x,y);c=float(np.clip(x@y,-1,1));s=np.linalg.norm(cr)
    if s<1e-9:
        if c>0:return Rotation.identity()
        basis=np.eye(3)[np.argmin(np.abs(x))]
        return Rotation.from_rotvec(np.pi*normalize(np.cross(x,basis)))
    return Rotation.from_rotvec(np.arctan2(s,c)*cr/s)

def local_swing(parent,local,delta):
    u,s,vt=np.linalg.svd(parent[:3,:3])
    if np.linalg.det(u@vt)<0 or s[0]/s[-1]>1.001:raise ValueError('mirrored/sheared or nonuniform parent requires another solver')
    pr=Rotation.from_matrix(u@vt)
    return (pr.inv()*delta*pr*Rotation.from_quat(local)).as_quat()

def target_knee(hip,knee,tip,anchor,pole):
    a,b=np.linalg.norm(knee-hip),np.linalg.norm(tip-knee);direct=normalize(anchor-hip);dist=np.linalg.norm(anchor-hip)
    reach=float(np.clip(dist,abs(a-b)+1e-8,a+b-1e-8))
    along=(a*a-b*b+reach*reach)/(2*reach);height=np.sqrt(max(0.,a*a-along*along))
    normal=knee-hip-direct*((knee-hip)@direct)
    if np.linalg.norm(normal)<1e-5:
        normal=pole-hip-direct*((pole-hip)@direct)
    return hip+direct*along+normalize(normal)*height,hip+direct*reach,abs(dist-reach)>1e-5

def correct(g,pose,keep,blend_frames=3):
    p,raw,s=pose;q=raw.copy();F=len(q);events=[]
    if keep.shape!=(F,len(robot.JOINTS)):raise ValueError('mask must match the eight declared rotation channels')
    for n,lower,tip,ctrl,pole in [(55,57,59,3,65),(60,62,64,67,70)]:
        ia,ib=robot.JOINTS.index(n),robot.JOINTS.index(lower)
        locked=keep[:,ia]|keep[:,ib];fixed=np.flatnonzero(locked)
        for i in np.flatnonzero(~locked):
            frame=lambda:robot.matrices(g,(p[i:i+1],q[i:i+1],s[i:i+1]))[0]
            m=frame();h,k,f,anc,pol=[m[j,:3,3] for j in [n,lower,tip,ctrl,pole]]
            local=0 if not len(fixed) else np.min(np.abs(fixed-i))
            blend=1. if not blend_frames or not len(fixed) else min(1.,local/blend_frames);blend=blend*blend*(3-2*blend)
            # Relax into the independent control over the inferred interval; no hidden reference ankle used.
            target=f+blend*(anc-f)
            try:
                goal,clamped,limited=target_knee(h,k,f,target,pol)
                upper=local_swing(m[6],q[i,n],swing(k-h,goal-h))
                old=q[i,n].copy();q[i,n]=upper;m=frame();k,f=[m[j,:3,3] for j in [lower,tip]]
                try:q[i,lower]=local_swing(m[n],q[i,lower],swing(f-k,clamped-k))
                except ValueError:q[i,n]=old;raise
            except ValueError as exc:events.append(dict(frame=int(i),leg=n,status='ABSTAIN',reason=str(exc)));continue
            events.append(dict(frame=int(i),leg=n,status='CLAMPED' if limited else 'SOLVED',mix=float(blend)))
    if not np.array_equal(q[:,robot.JOINTS][keep],raw[:,robot.JOINTS][keep]):raise AssertionError('postprocessing changed locked key')
    return q,events
