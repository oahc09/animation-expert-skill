"""Typed, portable fixture format for scalar and GLES2D palette comparison."""
import math
import numpy as np


def canonical(rows,palette_size):
    """Combine duplicate joint influences while preserving the weighted local point."""
    if not 0<palette_size<=32:raise ValueError('expected 1..32 palette entries')
    sums={}
    for joint,weight,x,y in rows:
        if type(joint) is not int or not 0<=joint<palette_size:raise ValueError('out-of-range joint')
        if not all(math.isfinite(v) for v in (weight,x,y)) or weight<0:raise ValueError('invalid influence')
        if weight==0:continue
        sums.setdefault(joint,[]).append((weight,x,y))
    if not sums:raise ValueError('zero total weight')
    totals=[]
    for i,parts in sums.items():
        w=math.fsum(v[0] for v in parts)
        totals.append((i,w,math.fsum(a*b for a,b,_ in parts)/w,math.fsum(a*b for a,_,b in parts)/w))
    total=math.fsum(r[1] for r in totals)
    return [(i,w/total,x,y) for i,w,x,y in sorted(totals,key=lambda q:(-q[1],q[0]))]


def pack(rows,width,palette_size):
    if width not in (2,4,8):raise ValueError('width must be 2, 4 or 8')
    keep=canonical(rows,palette_size)[:width];total=sum(q[1] for q in keep)
    ideal=[255*q[1]/total for q in keep];codes=[math.floor(v) for v in ideal]
    left=255-sum(codes)
    for k in sorted(range(len(keep)),key=lambda i:(-(ideal[i]-codes[i]),keep[i][0]))[:left]:codes[k]+=1
    out=np.zeros((width,4),np.float32)
    for j,((i,_,x,y),w) in enumerate(zip(keep,codes)):out[j]=(i,w,x,y)
    if not np.isfinite(out).all():raise ValueError('point outside float32 range')
    return out


def point(rows,palette,byte=False):
    matrix=np.asarray(palette,dtype=np.float64)
    if matrix.ndim!=3 or matrix.shape[1:]!=(2,3) or not np.isfinite(matrix).all():raise ValueError('invalid affine palette')
    out=np.zeros(2)
    for i,w,x,y in rows:
        out+=(w/(255 if byte else 1))*(matrix[int(i)]@np.array([x,y,1.]))
    return out


def choose(rows,palettes,tolerance):
    if not math.isfinite(tolerance) or tolerance<0 or not len(palettes):raise ValueError('missing error budget/poses')
    n=len(palettes[0])
    if any(len(p)!=n for p in palettes):raise ValueError('palette layout mismatch')
    full=canonical(rows,n);entries=[]
    for k in (2,4,8):
        packed=pack(rows,k,n)
        maximum=max(np.linalg.norm(point(full,p)-point(packed,p,True)) for p in palettes)
        entries.append({'width':k,'maxErrorPx':float(maximum)})
        if maximum<=tolerance:return {'path':'GLES','width':k,'tested':entries}
    return {'path':'CPU_FULL','tested':entries}
