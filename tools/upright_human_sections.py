"""Optional anatomical prior for an upright, fully visible human; no skin/bone names, parents or weights are consumed.
Fractions are stature ratios; limb width and the arm swing plane come from measured surface sections.
"""
import numpy as np
from tools.quad_landmarks import slices
from tools.mesh_rig import fit
def template(tri):
    t=np.asarray(tri,float);lo=t.min((0,1));hi=t.max((0,1));h=hi[1]-lo[1];mid=(hi+lo)/2;span=hi-lo
    if h<=0 or span.min()<=0 or span[0]<.22*h or span[0]>1.35*h:raise ValueError('declare upright Y-up human with free visible limbs')
    def sec(y):return slices(t,lo[1]+h*y)
    feet=sec(.075);knees=sec(.275)
    if len(feet)!=2 or len(knees)!=2:raise ValueError('two independent visible ankles and knees are needed')
    def two(v):return sorted(v,key=lambda q:q[0][0])
    feet,knees=two(feet),two(knees)
    if min(abs(b[0][0]-a[0][0]) for a,b in (feet,knees))<.035*h:raise ValueError('legs cannot be separated')
    rootx=np.mean([p[0] for p,a in feet]);pts=t.reshape(-1,3);registry=[]
    def point(kind,parent,x,y,z):registry.append(dict(id=kind,parent=parent,normalized=((np.array([x,lo[1]+y*h,z])-lo)/span).tolist()))
    def torso(y):
        b=sec(y)
        valid=[v for v in b if abs(v[0][0]-rootx)<.12*h]
        if valid:return max(valid,key=lambda v:v[1])[0][1]
        r=pts[(abs(pts[:,1]-(lo[1]+y*h))<.04*h)&(abs(pts[:,0]-rootx)<.10*h)]
        if len(r):return np.median(r[:,2])
        return mid[2]
    point('body',None,rootx,.53,torso(.53));point('chest','body',rootx,.695,torso(.695));point('neck','chest',rootx,.835,torso(.835));point('head','neck',rootx,.89,torso(.89))
    for idx,(side,sign) in enumerate([('minus',-1),('plus',1)]):
        ankle,knee=feet[idx][0],knees[idx][0]
        point(side+'Hip','body',rootx+sign*.055*h,.51,torso(.51));point(side+'Knee',side+'Hip',knee[0],.275,knee[1]);point(side+'Ankle',side+'Knee',ankle[0],.065,ankle[1])
        sx=rootx+sign*.105*h;point(side+'Arm','chest',sx,.795,torso(.795))
        # The elbow is halfway from a shoulder to the extreme hand, offset from fingertips by a half palm.
        edge=(lo[0] if sign<0 else hi[0]);ex=sx+.47*(edge-sx)
        b=slices(t[:,:,[1,0,2]],ex);v=[r for r in b if r[0][0]>lo[1]+.40*h]
        if not v:raise ValueError('separate upper limb slice absent')
        center=max(v,key=lambda r:r[1])[0];point(side+'Elbow',side+'Arm',ex,(center[0]-lo[1])/h,center[1])
    return registry
def predict(tri,res=48):
    t=np.asarray(tri,float)
    try:prior=template(t)
    except ValueError as e:return dict(decision='REVIEW',reason=str(e),nodes=[],worldBounds=[t.min((0,1)).tolist(),t.max((0,1)).tolist()])
    return fit(t,prior,res)
