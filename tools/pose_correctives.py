"""Schema-bounded, sparse two-joint post-skin corrections. Never extrapolate an unreviewed corner."""
import numpy as np
def rotate(points,a):
    c,s=np.cos(a),np.sin(a);return np.stack((points[:,0]*c-points[:,1]*s,points[:,0]*s+points[:,1]*c),axis=1)

def axes(axis_x,axis_y,coordinates):
    x=np.asarray(axis_x,float);y=np.asarray(axis_y,float)
    if coordinates not in ('linear','bend-deficit-degrees'):raise ValueError('unknown interpolation coordinates')
    if any(a.ndim!=1 or len(a)<2 or not np.isfinite(a).all() or np.any(np.diff(a)<=0) for a in (x,y)):raise ValueError('strict finite axes required')
    if coordinates=='bend-deficit-degrees' and any(np.max(np.abs(axis))>=175 or np.any((axis[:-1]<0)&(axis[1:]>0)) for axis in (x,y)):raise ValueError('bend deficit expects separate signed intervals less than 175 degrees and explicit zero corner')
    return x,y

def bake(axis_x,axis_y,samples,*,tolerance,coordinates='linear'):
    x,y=axes(axis_x,axis_y,coordinates)
    if not np.isfinite(tolerance) or tolerance<0:raise ValueError('nonnegative tolerance required')
    values=[]
    for a in x:
        for b in y:
            if (a,b) not in samples:raise ValueError('missing authored corner')
            before,target,frames=samples[a,b];before=np.asarray(before,float);target=np.asarray(target,float);frames=np.asarray(frames,float)
            if before.ndim!=2 or before.shape[1]!=2 or before.shape!=target.shape or frames.shape!=(len(before),) or not all(np.isfinite(v).all() for v in (before,target,frames)):raise ValueError('invalid paired poses')
            values.append(rotate(target-before,-frames))
    grid=np.array(values).reshape(len(x),len(y),-1,2)
    ids=np.flatnonzero(np.linalg.norm(grid,axis=-1).max((0,1))>tolerance)
    s=grid[:,:,ids,:];scale=max(float(np.abs(s).max())/32767 if s.size else 0.,1e-12)
    q=np.rint(s/scale).astype(np.int16)
    return {'schema':1,'coordinates':coordinates,'axisX':x.tolist(),'axisY':y.tolist(),'vertexCount':int(grid.shape[2]),'indices':ids.tolist(),'scale':scale,'cornersI16':q.tolist(),'dropTolerance':tolerance}

def apply(asset,angles,points,frames):
    p=np.asarray(points,float);a,b=map(float,angles);frame=np.asarray(frames,float)
    if asset.get('schema')!=1 or p.shape!=(asset['vertexCount'],2) or frame.shape!=(len(p),) or not np.isfinite([a,b]).all() or not np.isfinite(p).all() or not np.isfinite(frame).all():raise ValueError('invalid pose or table')
    mode=asset.get('coordinates','linear')
    x,y=axes(asset['axisX'],asset['axisY'],mode)
    stored=asset['indices']
    if not isinstance(stored,list) or any(type(k) is not int or k<0 or k>=len(p) for k in stored) or len(set(stored))!=len(stored):raise ValueError('invalid sparse vertex indices')
    ids=np.array(stored,int);grid=np.asarray(asset['cornersI16']);scale=asset['scale']
    if type(scale) not in (int,float) or not np.isfinite(scale) or scale<=0:raise ValueError('invalid sparse correction scale')
    if len(ids):
        if grid.shape!=(len(x),len(y),len(ids),2) or not np.issubdtype(grid.dtype,np.integer) or np.any(np.abs(grid.astype(float))>32767):raise ValueError('invalid sparse correction storage')
    elif grid.shape!=(len(x),len(y),0):raise ValueError('invalid empty sparse correction storage')
    if a<x[0] or a>x[-1] or b<y[0] or b>y[-1]:return p.copy(),'OUTSIDE_AUTHORED_RANGE'
    i=min(np.searchsorted(x,a,side='right')-1,len(x)-2);j=min(np.searchsorted(y,b,side='right')-1,len(y)-2)
    # For thin-strip thickness only: a rigidly blended normal contracts with (1-cos angle),
    # not linearly in degrees. Explicit author choice, never extrapolates or changes asymmetry sign.
    def weight(z,l,h):
        if mode=='linear':return (z-l)/(h-l)
        if mode!='bend-deficit-degrees' or l<0<h or max(abs(l),abs(h))>=175:raise ValueError('unsupported bend interval')
        f=lambda degree:np.sin(np.radians(float(degree))*.5)**2
        return (f(z)-f(l))/(f(h)-f(l))
    u,v=weight(a,x[i],x[i+1]),weight(b,y[j],y[j+1])
    if len(ids)==0:return p.copy(),'NO_OFFSETS'
    da=((1-u)*(1-v)*grid[i,j]+u*(1-v)*grid[i+1,j]+(1-u)*v*grid[i,j+1]+u*v*grid[i+1,j+1])*asset['scale']
    out=p.copy();out[ids]+=rotate(da,frame[ids]);return out,'APPLIED'
