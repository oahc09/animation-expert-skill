"""Match incoming/outgoing spatial angular impulses on discrete SO(3) samples without altering locks."""
import numpy as np
from scipy.spatial.transform import Rotation as R

def match(rot, keep, span=2):
    q=np.asarray(rot,float);keep=np.asarray(keep,bool);out=q.copy()
    if q.shape!=keep.shape+(4,) or span<1 or not np.isfinite(q).all():raise ValueError('finite XYZW track required')
    for j in range(q.shape[1]):
        gap=np.flatnonzero(~keep[:,j])
        if len(gap)<2 or not (np.diff(gap)==1).all():continue
        left,right=gap[0]-1,gap[-1]+1
        n=min(span,len(gap)//2)
        for edge,sgn in ((left,1),(right,-1)):
            src=edge-sgn
            if not (0<=src<len(q) and 0<=edge<len(q) and keep[edge,j] and keep[src,j]):continue
            start=R.from_quat(q[edge,j]);prev=R.from_quat(q[src,j]);step=start*prev.inv()
            # One sample of constant boundary spatial velocity. Difference to the candidate is
            # a rotation vector (not subtraction of Euler angles). Remove the impulse at sample 1;
            # smoothly return to the original interior at sample n+1. Left/right supports disjoint.
            offset=((step*start)*R.from_quat(q[edge+sgn,j]).inv()).as_rotvec()
            for m in range(1,n+1):
                t=(m-1)/n;decay=1.-t*t*(3-2*t)
                i=edge+sgn*m;new=(R.from_rotvec(offset*decay)*R.from_quat(q[i,j])).as_quat()
                out[i,j]=new if new@q[i,j]>=0 else -new
    return out

def max_boundary_jump(q,keep,fps):
    a=np.asarray(q);vals=[]
    for j in range(keep.shape[1]):
        gap=np.flatnonzero(~keep[:,j])
        if not len(gap):continue
        for edge,sgn in ((gap[0]-1,1),(gap[-1]+1,-1)):
            prev=edge-sgn
            if prev<0 or prev>=len(a) or not keep[prev,j]:continue
            b=R.from_quat(a[edge,j]);old=b*R.from_quat(a[prev,j]).inv();new=R.from_quat(a[edge+sgn,j])*b.inv()
            vals.append(float(np.linalg.norm((new*old.inv()).as_rotvec())*fps*180/np.pi))
    return max(vals,default=None)
