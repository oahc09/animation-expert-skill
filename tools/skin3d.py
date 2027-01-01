"""Represent 3D bind vertices or per-influence local vertices without applying inverse bind twice."""
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation
from tools.volumetric_binding import normalize,pack


def affine(a):
    a=np.asarray(a,dtype=float)
    if a.ndim!=3 or a.shape[1:]!=(4,4) or not len(a) or not np.all(np.isfinite(a)) or not np.allclose(a[:,3],[0,0,0,1],atol=1e-7,rtol=0):
        raise ValueError('expected finite affine palette')
    return a


def points(p):
    p=np.asarray(p,float)
    if p.ndim!=2 or p.shape[1]!=3 or not len(p) or not np.all(np.isfinite(p)):raise ValueError('invalid positions')
    return p


def rooted(world,root):
    w,r=affine(world),affine([root])[0]
    if abs(np.linalg.det(r[:3,:3]))<1e-12:raise ValueError('singular render root')
    return np.linalg.inv(r)@w


def h(p):return np.concatenate((p,np.ones(p.shape[:-1]+(1,),dtype=p.dtype)),axis=-1)


def full(p,w,world,ib,root):
    p,w=points(p),normalize(w);world,ib=rooted(world,root),affine(ib)
    if len(world)!=len(ib) or w.shape!=(len(p),len(ib)):raise ValueError('bind layout does not match')
    return np.einsum('vj,jab,vb->va',w,(world@ib)[:,:3],h(p))


@dataclass(frozen=True)
class Packed:
    width:int
    indices:np.ndarray
    weights:np.ndarray
    positions:np.ndarray
    local:bool

    def validate(self,n):
        k=self.width;i=self.indices;w=self.weights;p=self.positions
        if k not in (2,4,8) or not 1<=n<=32 or i.dtype!=np.uint8 or w.dtype!=np.uint8 or i.ndim!=2 or not len(i) or i.shape[1]!=k or w.shape!=i.shape or i.max()>=n:raise ValueError('invalid GPU influence span')
        if not np.all(w.sum(1)==255) or p.shape!=((len(i),k,3) if self.local else (len(i),3)) or p.dtype!=np.float32 or not np.isfinite(p).all():raise ValueError('invalid packed weight/position stream')
        return self


def encode(p,w,ib,k,local):
    p,w=points(p),normalize(w);ib=affine(ib)
    if w.shape!=(len(p),len(ib)) or len(ib)>32:raise ValueError('unsupported palette layout')
    idx,q,_,_=pack(w,k)
    if idx.shape[1]<k:
        pad=((0,0),(0,k-idx.shape[1]));idx=np.pad(idx,pad);q=np.pad(q,pad)
    pos=np.einsum('vkij,vj->vki',ib[idx][:,:,:3],h(p)) if local else p
    return Packed(k,idx.astype(np.uint8),q,pos.astype(np.float32),local).validate(len(ib))


def palette(stream,world,ib,root):
    w=rooted(world,root);b=affine(ib)
    if len(w)!=len(b):raise ValueError('world/inverse bind joints differ')
    stream.validate(len(b))
    return (w if stream.local else w@b).astype(np.float32)


def scalar(stream,mat):
    """Reference uses the exact float32 transport and highp accumulation order."""
    mat=affine(mat).astype(np.float32);stream.validate(len(mat));r=np.zeros((len(stream.indices),3),np.float32)
    for i in range(stream.width):
        p=stream.positions[:,i] if stream.local else stream.positions
        x=np.einsum('vab,vb->va',mat[stream.indices[:,i],:3],h(p))
        r+=x*(stream.weights[:,i,None].astype(np.float32)/np.float32(255))
    return r


def qmul(a,b):
    return np.r_[a[3]*b[:3]+b[3]*a[:3]+np.cross(a[:3],b[:3]),a[3]*b[3]-np.dot(a[:3],b[:3])]


def dq_rigid(p,w,transforms,signs=None):
    """Bind-coordinate, scalar rigid dual-quaternion blend. Reject reflection/scale/shear explicitly."""
    p,w,m=points(p),normalize(w),affine(transforms)
    if w.shape!=(len(p),len(m)):raise ValueError('weights/palette differ')
    R=m[:,:3,:3]
    if not np.allclose(R.transpose(0,2,1)@R,np.eye(3),atol=1e-6,rtol=0) or not np.allclose(np.linalg.det(R),1,atol=1e-6,rtol=0):raise ValueError('rigid transforms only')
    real=Rotation.from_matrix(R).as_quat();dual=np.array([.5*qmul(np.r_[t,0.],q) for q,t in zip(real,m[:,:3,3])])
    if signs is not None:
        s=np.asarray(signs)
        if s.shape!=(len(m),) or not np.all(np.isin(s,[-1,1])):raise ValueError('invalid quaternion signs')
        real*=s[:,None];dual*=s[:,None]
    aligned=w*np.where(real[w.argmax(axis=1)]@real.T<0,-1.,1.)
    r,d=aligned@real,aligned@dual;length=np.linalg.norm(r,axis=1,keepdims=True)
    if np.any(length<1e-8):raise ValueError('degenerate dual quaternion blend')
    r/=length;d/=length;d-=r*np.sum(r*d,axis=1,keepdims=True)
    tr=np.array([2*qmul(b,a*[-1,-1,-1,1])[:3] for a,b in zip(r,d)])
    return Rotation.from_quat(r).apply(p)+tr

def full_local(local_points,w,world,root):
    """Uncompressed points can differ across influences, including artist-authored local offsets."""
    world=rooted(world,root);w=normalize(w);p=np.asarray(local_points,float)
    if p.shape!=(len(w),len(world),3) or w.shape[1]!=len(world) or not np.isfinite(p).all():raise ValueError('invalid local influence points')
    return np.einsum('vj,jab,vjb->va',w,world[:,:3],h(p))


def encode_local(local_points,w,k):
    w=normalize(w);p=np.asarray(local_points,dtype=float)
    if p.shape!=(*w.shape,3) or not np.all(np.isfinite(p)) or w.shape[1]>32:raise ValueError('invalid local influence point span')
    i,q,_,_=pack(w,k)
    if i.shape[1]<k:
        padding=((0,0),(0,k-i.shape[1]));i=np.pad(i,padding);q=np.pad(q,padding)
    return Packed(k,i.astype('u1'),q,p[np.arange(len(p))[:,None],i].astype('f4'),True).validate(w.shape[1])


def choose_path(measured,tolerance):
    """Only select against a complete like-for-like measured error; missing estimates are not evidence."""
    if not np.isfinite(tolerance) or tolerance<0 or set(measured)!={2,4,8}:raise ValueError('three measured widths and a finite nonnegative budget required')
    if not all(np.isfinite(v) and v>=0 for v in measured.values()):raise ValueError('invalid transport error')
    for k in (2,4,8):
        if measured[k]<=tolerance:return 'GLES_'+str(k)
    return 'CPU_FULL'
