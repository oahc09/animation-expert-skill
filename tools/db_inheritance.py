"""Canonical Y-up formulation of the pinned DragonBones nonsurface setup-pose inheritance. No animation offsets or armature flips."""
import math

def build(local,params,parent,parent_state):
    from tools.rig_import import compose
    rot,skew,sx,sy,(position,rotation,scale,reflection)=params
    if parent is None:return local,(rot,sx)
    a,b,c,d,tx,ty=parent;px,py=local[-2:];outxy=(a*px+b*py+tx,c*px+d*py+ty) if position else (px,py)
    def axes(r,k):return (sx*math.cos(r),-sy*math.sin(r+k),sx*math.sin(r),sy*math.cos(r+k),px,py)
    if scale:
        r=rot if rotation else rot-parent_state[0]
        basis=compose(parent,axes(r,skew))[:4]
        # Preserve author sign continuity for a needed decomposition rather than unconditionally imposing an orthogonal parent.
        ux,uy=basis[0],basis[2];mag=math.hypot(ux,uy)
        if mag<1e-14:angle=0.;signed=0.
        else:
            signed=-mag if sx<0 and ux<0 else mag
            angle=math.atan2(uy,ux)-(math.pi if signed<0 else 0.)
        return (*basis,*outxy),(angle,signed)
    if rotation:
        if math.hypot(a,c)<1e-14:raise ValueError('singular parent X axis; cannot determine inherited rotation')
        theta=math.atan2(c,a);mirrored=a*d-b*c<0
        rot=theta+(-rot if mirrored else rot)
        if mirrored and reflection:skew+=math.pi
    return (*axes(rot,skew)[:4],*outxy),(rot,sx)
