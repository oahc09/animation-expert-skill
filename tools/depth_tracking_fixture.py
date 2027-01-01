"""Deterministic orthographic RGB fixture with per-pixel frontmost material. Camera-scaled xy is sampled at integer pixels.
This is a diagnostic alternate reference, not a GPU or a reconstruction observer. Face IDs remain scoring only.
"""
import numpy as np

def paint(xy,z,col,w,h,tile=12):
    xy=np.asarray(xy,dtype=float);z=np.asarray(z,dtype=float);col=np.asarray(col)
    if not(w>0 and h>0 and tile>0 and xy.ndim==3 and xy.shape[1:]==(3,2) and z.shape==xy.shape[:2] and col.shape==(len(z),3) and np.isfinite(xy).all() and np.isfinite(z).all()):raise ValueError('invalid finite projected triangles/depths')
    face=np.full((h,w),-1,'int32');depth=np.full((h,w),-np.inf);im=np.zeros((h,w,3),'uint8');im[:]=[22,40,52];im[::12,:]=[26,45,56];im[:,::12]=[26,45,56]
    if len(z)==0:return im,face,depth
    minxy,maxxy=xy.min(1),xy.max(1);a,b=xy[:,0]-xy[:,2],xy[:,1]-xy[:,2];det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    # Conservative pixel centres only; sample support/barycentric inequalities agree with the independent surface oracle.
    for y0 in range(max(0,int(np.floor(minxy[:,1].min()))),min(h,int(np.ceil(maxxy[:,1].max()))+1),tile):
        hh=min(tile,h-y0)
        for x0 in range(max(0,int(np.floor(minxy[:,0].min()))),min(w,int(np.ceil(maxxy[:,0].max()))+1),tile):
            ww=min(tile,w-x0);i=np.flatnonzero((minxy[:,0]<=x0+ww-1+1e-6)&(maxxy[:,0]>=x0-1e-6)&(minxy[:,1]<=y0+hh-1+1e-6)&(maxxy[:,1]>=y0-1e-6)&(abs(det)>1e-8))
            if not len(i):continue
            yy,xx=np.mgrid[y0:y0+hh,x0:x0+ww];dx=xx[...,None]-xy[i,2,0];dy=yy[...,None]-xy[i,2,1]
            u=(dx*b[i,1]-dy*b[i,0])/det[i];v=(a[i,0]*dy-a[i,1]*dx)/det[i]
            hit=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7);dz=np.where(hit,u*z[i,0]+v*z[i,1]+(1-u-v)*z[i,2],-np.inf)
            k=np.argmax(dz,axis=-1);front=np.take_along_axis(dz,k[...,None],axis=-1)[...,0];keep=np.isfinite(front);fi=i[k]
            face[y0:y0+hh,x0:x0+ww][keep]=fi[keep];depth[y0:y0+hh,x0:x0+ww][keep]=front[keep];im[y0:y0+hh,x0:x0+ww][keep]=col[fi[keep]]
    return im,face,depth

def render(r,xy,z,camera):
    # Orthographic basis is right-handed [right,up,eye]; y points down only in pixel space.
    local=np.stack([xy[:,:,0]/camera[0],-xy[:,:,1]/camera[0],z],axis=-1)
    norm=np.cross(local[:,1]-local[:,0],local[:,2]-local[:,0]);norm/=np.maximum(1e-12,np.linalg.norm(norm,axis=1))[:,None]
    light=np.array([-.38,.76,.53]);basisLight=np.array([r.right@light,r.up@light,r.eye@light]);sh=.38+.62*np.maximum(0,norm@basisLight)
    mat=np.concatenate([np.tile(c,(len(t),1)) for _,_,t,c,_,_,_ in r.pr]);col=(255*np.clip(sh[:,None]*mat,0,1)**(1/2.2)).astype('uint8')
    return paint(xy,z,col,r.w,r.h)
