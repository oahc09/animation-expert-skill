"""Independent geometric score for forecasts frozen from causal Wave RGB measurements only."""
import numpy as np
from tools.robot_raster import RobotRaster
from tools.visible_tracks_case import vertices,surface_ray
from tools.track_parameter_audit import audit
def score(asset,cases,forecast):
    r=RobotRaster(asset,384,318);clip='Wave';rows=cases['points'];first=rows[0];start=first['sourceFrame']
    def cam(f):
        dx=round(9*np.sin((f-2)*.15));dy=round(3*np.sin((f-2)*.16))
        return [43,189+dx,267+dy],[dx,dy]
    v,n,z=vertices(r,clip,start,cam(start)[0]);where=[]
    for pt in first['points']:
        triangle,bary,_=surface_ray(v,z,np.array(pt['xy']));assert triangle is not None;where.append((triangle,bary))
    times=r.seq[clip][0];truth={k:[] for k in forecast if k!='translation'}
    for f in rows[26:32]:
        frame=f['sourceFrame'];camera,offset=cam(frame);v,n,z=vertices(r,clip,frame,camera)
        for j,(tri,uv) in enumerate(where):
            k=first['points'][j]['part']+str(j).zfill(2);xy=uv@v[tri];_,_,near=surface_ray(v,z,xy)
            vis=(near is not None and 0<=xy[0]<384 and 0<=xy[1]<318 and abs(near-uv@z[tri])<1e-7)
            truth[k].append({'atUs':int(round(times[frame]*1e6)),'xy':(xy-offset).tolist() if vis else None})
    return {k:audit(forecast[k],v) for k,v in truth.items()}
