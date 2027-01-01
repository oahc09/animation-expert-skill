"""Score a frozen reduced human rig against the 19-node Cesium convention. Never pass reference skeleton to fitting."""
import json,sys
from pathlib import Path
import numpy as np
from tools.quad_rig_case import score
def truth(bones):
    norm=lambda s:s.removeprefix('Skeleton_')
    roots={norm(k):(norm(p),np.asarray(v)) for k,p,v in bones}
    alias={'body':'torso_joint_1','chest':'torso_joint_3','neck':'neck_joint_1','head':'neck_joint_2'}
    # Names change between the two releases; role comes from the original chain in either rig, not from nearest proposed pivot.
    kids={n:[k for k,(p,v) in roots.items() if p==n] for n in roots}
    for side,raw in [('plus','L'),('minus','R')]:
        shoulder=next(k for k in kids['torso_joint_3'] if 'arm_joint_'+raw in k);elbow=next(k for k in kids[shoulder] if 'arm_' in k)
        for s,original in [('Arm',shoulder),('Elbow',elbow),('Hip','leg_joint_'+raw+'_1'),('Knee','leg_joint_'+raw+'_2'),('Ankle','leg_joint_'+raw+'_3')]:alias[side+s]=original
    rev={v:k for k,v in alias.items()};edges=set()
    for k,v in alias.items():
        p=roots[v][0]
        while p in roots and p not in rev:p=roots[p][0]
        if p in rev:edges.add((k,rev[p]))
    return {k:roots[v][1] for k,v in alias.items()},edges
def canonicalize(r):
    import copy
    r=copy.deepcopy(r);rename=lambda s:s.replace('left','plus').replace('right','minus') if s else s
    for n in r['nodes']:n['id']=rename(n['id']);n['parent']=rename(n['parent'])
    return r
if __name__=='__main__':
    for name in ('CesiumMan','RiggedFigure'):
        p=Path(sys.argv[1])/name;q,edges=truth(json.loads((p/'authored-pivots.score-only.json').read_bytes()))
        for mode in ('cartoon','measured'):
            r=canonicalize(json.loads((p/(mode+'-before-reference.json')).read_bytes()))
            m=score(r,q,edges);print(name,mode,r['decision'],m['acceptedJoints'],m['acceptedEdges'],m['needsCorrection']);print([(x['id'],[round(v,3) for v in np.array(x['world'])-q[x['id']]]) for x in r['nodes']] if mode=='measured' else '')
