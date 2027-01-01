"""Build GPU-ready bindings and an independently CPU-baked world-space reference from original glTF data."""
from pathlib import Path
import numpy as np
from tools.robot_raster import RobotRaster
from tools.robot_motion import SHA
import hashlib
def payloads(asset):
 r=RobotRaster(Path(asset))
 if hashlib.sha256(Path(asset).read_bytes()).hexdigest()!=SHA:raise ValueError('unexpected source model')
 F=65;rows=[];tri=[];bakes=[];palette=[];idx=0;vcount=0
 for n,p,faces,col,skin,morph,_ in r.pr:
    jbase=idx
    if skin is None:
        mats=r.mm['Dance'][:F,n,None];indices=np.zeros((len(p),4),int);w=np.zeros((len(p),4));w[:,0]=1
    else:
        joints,inv,indices,w=skin;mats=r.mm['Dance'][:F,joints]@inv
    palette.append(mats);idx+=mats.shape[1]
    m=np.zeros((len(p),3,3))
    if morph:m=np.stack(morph,axis=1)
    weights=r.morph[('Dance',13)][:F]
    pm=p[None,:,:]+np.einsum('fk,vkc->fvc',weights,m)
    # Distinct CPU oracle evaluates full weighted point transforms in float64, converted only on upload.
    deformed=np.zeros_like(pm)
    for k in range(4):
        mx=mats[:,indices[:,k]]
        deformed+=(np.einsum('fvij,fvj->fvi',mx[:,:,:3,:3],pm)+mx[:,:,:3,3])*w[None,:,k,None]
    colors=np.tile(col,(len(p),1));rows.append(np.c_[p,colors,indices+jbase,w,m.reshape(len(p),9)])
    bakes.append(deformed);tri.append(faces+vcount);vcount+=len(p)
 pp=np.concatenate(palette,axis=1).transpose(0,1,3,2).reshape(F,-1,4).astype('float32')
 mm=np.zeros((F,1,4),'float32');mm[:,0,:3]=r.morph[('Dance',13)][:F];pp=np.ascontiguousarray(np.concatenate([pp,mm],axis=1))
 pos=np.concatenate(bakes,axis=1);one=np.ones((F,vcount,1))
 return np.ascontiguousarray(np.concatenate(rows),'float32'),np.ascontiguousarray(np.concatenate(tri),'uint32'),pp,np.ascontiguousarray(np.concatenate([pos,one],axis=2),'float32')
