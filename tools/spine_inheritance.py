"""Source-oriented 2-D inheritance in unit skeleton space, independent of native generic QR modes.

Only the parent-to-world bone frame is input. Skeleton-wide reflection/scale is not a per-bone field.
Degenerate source baselines produce a diagnostic instead of an invented inverse.
"""
from math import cos,sin,radians,hypot,atan2
MODES=('normal','onlyTranslation','noRotationOrReflection','noScale','noScaleOrReflection')
def linear_axes(rotation,shear_x,shear_y,sx,sy):
    x,y=radians(rotation+shear_x),radians(90+rotation+shear_y)
    return sx*cos(x),sy*cos(y),sx*sin(x),sy*sin(y)
def product(m,n):
    a,b,c,d=m;e,f,g,h=n
    return a*e+b*g,a*f+b*h,c*e+d*g,c*f+d*h
def frame(parent,local,mode,ang,hx,hy,sx,sy):
    a,b,c,d,x,y=parent;px=a*local[4]+b*local[5]+x;py=c*local[4]+d*local[5]+y
    if mode=='normal':return (*product(parent[:4],local[:4]),px,py)
    if mode=='onlyTranslation':return (*local[:4],px,py)
    det=a*d-b*c
    if mode=='noRotationOrReflection':
        # A stretched/rotated parent retains its stretch measured on its first axis
        # and perpendicular separation (unsigned area divided by that axis length).
        n=hypot(a,c)
        if n*n<=.0001:raise ValueError('first parent axis too small for declared noRotationOrReflection profile')
        ux,uy=a/n,c/n;v=abs(det)/n
        # Rotate the positive diagonal stretch into world axes, no handedness change.
        k=(n*ux*ux+v*uy*uy,(n-v)*ux*uy,(n-v)*ux*uy,n*uy*uy+v*ux*ux)
        return (*product(k,local[:4]),px,py)
    if mode not in ('noScale','noScaleOrReflection'):raise ValueError('unknown inherit mode')
    t=radians(ang);u=a*cos(t)+b*sin(t);v=c*cos(t)+d*sin(t);n=hypot(u,v)
    if n<=1e-5:raise ValueError('projected child axis too small for declared noScale profile')
    u/=n;v/=n;sign=(-1 if mode=='noScale' and det<0 else 1)
    return (*product((u,-v*sign,v,u*sign),linear_axes(0,hx,hy,sx,sy)),px,py)
