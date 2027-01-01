"""Declared generic Y-up, forward +Z quadruped tree; geometry adaptation accepts confirmed supports only."""
import numpy as np
from tools.quad_landmarks import infer
from tools.mesh_rig import fit

def predict(faces,res=48,use_support=True,pins=None):
    faces=np.asarray(faces,float)
    lo,hi=faces.min((0,1)),faces.max((0,1));ext=hi-lo
    roi=infer(faces)
    if use_support and roi['decision']!='CANDIDATE':
        return {'decision':'REVIEW','problem':['MISSING_FOUR_FOOT_SUPPORT'],'nodes':[],'resolution':res},roi
    # Broad model-space prior includes room for a tail behind the pelvis.
    t=[dict(id='pelvis',parent=None,normalized=[.5,.56,.40]),dict(id='chest',parent='pelvis',normalized=[.5,.59,.67])]
    for k,side in [('hind',.32),('fore',.68)]:
        for label,sx in [('Minus',.24),('Plus',.76)]:
            key=k+label;ground=np.array([sx,.055,side])
            if use_support and roi['decision']=='CANDIDATE':ground=(np.array(roi['landmarks'][key])-lo)/ext
            z=ground[2];x=ground[0]
            # These fixed priors are not artist elbows: geometry chooses occupied/medial alternatives.
            for name,parent,point in [
                ('Upper','pelvis' if k=='hind' else 'chest',[x,.53,z+(.035 if k=='hind' else .01)]),
                ('Bend',key+'Upper',[x,.285,z+(.025 if k=='hind' else -.014)]),
                ('Tip',key+'Bend',ground.tolist())]:
                t.append(dict(id=key+name,parent=parent,normalized=point))
    return fit(faces,t,res,pins),roi
