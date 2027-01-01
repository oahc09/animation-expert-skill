"""Locate actual surface transitions on an upright A-pose (two distinct legs and arms).
Four-to-two-foot tricks and other silhouette classes are outside the declared mode; abstain rather than mirror missing limbs.
"""
import numpy as np
from tools.quad_landmarks import slices
from tools.mesh_rig import fit
def locate(tri):
    t=np.asarray(tri,float);lo=t.min((0,1));hi=t.max((0,1));h=hi[1]-lo[1];ext=hi-lo
    if h<=0 or ext.min()<=0:raise ValueError('expected upright 3D mesh')
    # Horizontal broad phase; keep complete triangles, skip only faces wholly off this plane.
    def horizontal(f):
        y=lo[1]+f*h/100;active=(mn<y)&(mx>=y)
        return sorted(slices(t[active],y),key=lambda r:r[0][0]) if active.any() else []
    mn,mx=t[:,:,1].min(1),t[:,:,1].max(1)
    samples={i:horizontal(i) for i in range(5,95)}
    pair=lambda b:len(b)==2 and b[1][0][0]-b[0][0][0]>.035*h and min(r[1] for r in b)>.17*max(r[1] for r in b)
    trunk=lambda b:len(b)==1
    hip=next((i for i in range(32,56) if all(pair(samples[k]) for k in (i-2,i-1,i)) and all(trunk(samples[k]) for k in (i+1,i+2,i+3))),None)
    arm=lambda b:len(b)==3 and b[0][0][0]<b[1][0][0]-.035*h and b[1][0][0]+.035*h<b[2][0][0] and min(b[0][1],b[2][1])>.13*b[1][1]
    shoulder=next((i for i in range(60,83) if all(arm(samples[k]) for k in (i-2,i-1,i)) and all(trunk(samples[k]) for k in (i+1,i+2))),None)
    if hip is None or shoulder is None or shoulder-hip<12:raise ValueError('cannot verify limb-to-trunk junctions')
    neckCandidates=[i for i in range(shoulder+3,min(92,shoulder+18)) if trunk(samples[i]) and samples.get(i-4) and samples.get(i+4) and samples[i][0][1]<.65*min(max(a for _,a in samples[i-4]),max(a for _,a in samples[i+4]))]
    if not neckCandidates:raise ValueError('no isolated neck bottleneck above shoulder')
    neck=min(neckCandidates,key=lambda i:samples[i][0][1]);ankle=6;knee=round((hip+ankle)/2)
    if not pair(samples[ankle]) or not pair(samples[knee]):raise ValueError('missing support')
    nodes=[];mark={}
    def add(name,parent,hundred,c):
        pos=np.array([c[0],lo[1]+hundred*h/100,c[1]]);nodes.append(dict(id=name,parent=parent,normalized=((pos-lo)/ext).tolist()));mark[name]=pos.tolist()
    def center(k):return max(samples[k],key=lambda q:q[1])[0]
    add('body',None,hip+3,center(hip+3));add('chest','body',shoulder+2,center(shoulder+2));add('neck','chest',neck-1,center(neck-1));add('head','neck',neck+2,center(neck+2))
    for j,(s,edge) in enumerate([('minus',0),('plus',2)]):
        add(s+'Hip','body',hip-1,samples[hip-1][j][0]);add(s+'Knee',s+'Hip',knee,samples[knee][j][0]);add(s+'Ankle',s+'Knee',ankle,samples[ankle][j][0])
        armend=samples[shoulder][edge][0];velocity=(armend-samples[shoulder-2][edge][0])/2
        shoulderXY=armend+2*velocity;add(s+'Arm','chest',shoulder+2,shoulderXY)
        hand=hi[0] if j else lo[0];x=shoulderXY[0]+.47*(hand-shoulderXY[0]);armSlices=slices(t[:,:,[1,0,2]],x)
        armCentres=[r for r in armSlices if r[0][0]>lo[1]+.40*h]
        if not armCentres:raise ValueError('separate arm section absent')
        cy,cz=max(armCentres,key=lambda q:q[1])[0];add(s+'Elbow',s+'Arm',(cy-lo[1])*100/h,[x,cz])
    return nodes,{'hipMergePercent':hip,'shoulderMergePercent':shoulder,'neckBottleneckPercent':neck,'measuredSeedWorld':mark}
def predict(tri,res=48,pins=None):
    t=np.asarray(tri,float)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or len(t)==0 or not np.isfinite(t).all():raise ValueError('finite triangle soup expected')
    try:r,d=locate(t)
    except ValueError as e:return {'decision':'REVIEW','reason':str(e),'nodes':[],'worldBounds':[t.min((0,1)).tolist(),t.max((0,1)).tolist()]}
    q=fit(t,r,res,pins=pins);q['junctions']=d;return q
