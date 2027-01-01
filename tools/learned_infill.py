"""Offline conditional low-rank motion infill fitted from measured/authored rotations.
No network or pretrained-model downloads. A True key is protected at every stage.
"""
from dataclasses import dataclass
import numpy as np
from scipy.interpolate import CubicSpline

def unit(q):
    q=np.asarray(q,float);n=np.linalg.norm(q,axis=-1,keepdims=True)
    if not np.isfinite(q).all() or (n<1e-8).any():raise ValueError('degenerate or nonfinite quaternion')
    return q/n

def align(q):
    q=unit(q).copy()
    for i in range(1,len(q)):
        q[i]*=np.where((q[i]*q[i-1]).sum(-1)<0,-1.,1.)[:,None]
    return q

def protect(result,target,keep):
    result=unit(result)
    result[keep]=target[keep]
    return result

@dataclass
class Prior:
    mean:np.ndarray
    basis:np.ndarray
    shape:tuple
    ridge:float
    def predict(self,values,keep,seed=0,diversity=0.):
        known=np.broadcast_to(keep[:,:,None],self.shape).ravel();flat=np.asarray(values).ravel()
        if not known.any() or flat.size!=known.size or not np.isfinite(flat[known]).all():raise ValueError('missing observed keys or shape mismatch')
        b=self.basis[:,known];h=b@b.T+self.ridge*np.eye(len(b))
        z=np.linalg.solve(h,b@(flat[known]-self.mean[known]))
        if diversity:
            if not 0<=diversity<=1:raise ValueError('diversity must be [0,1]')
            noise=np.random.default_rng(seed).normal(size=len(z))
            z+=diversity*np.sqrt(self.ridge)*np.linalg.solve(np.linalg.cholesky(h).T,noise)
        return protect((self.mean+z@self.basis).reshape(self.shape),values,keep)

def fit(windows,rank=14,ridge=.006):
    w=np.array(windows,float)
    if w.ndim!=4 or w.shape[-1]!=4 or len(w)<2 or not np.isfinite(w).all() or ridge<=0:raise ValueError('invalid training clips')
    flat=w.reshape(len(w),-1);mean=flat.mean(0)
    _,s,v=np.linalg.svd(flat-mean,full_matrices=False)
    valid=min(rank,np.count_nonzero(s>1e-7))
    if valid<1:raise ValueError('no variation in training data')
    return Prior(mean,v[:valid]*s[:valid,None]/np.sqrt(len(w)-1),w.shape[1:],ridge)

def spline(values,keep):
    pred=np.zeros_like(values)
    for j in range(keep.shape[1]):
        idx=np.flatnonzero(keep[:,j])
        if len(idx)<2:raise ValueError('spline needs two observed keys on each joint')
        pred[:,j]=CubicSpline(idx,values[idx,j],bc_type='natural')(np.arange(len(keep)))
    return protect(pred,values,keep)

def nearest(values,keep,windows):
    w=np.array(windows);dist=((w[:,keep]-values[keep])**2).mean((1,2))
    return protect(w[np.argmin(dist)].copy(),values,keep)

def angles(a,b):
    return np.degrees(2*np.arccos(np.clip(np.abs((unit(a)*unit(b)).sum(-1)),0,1)))
