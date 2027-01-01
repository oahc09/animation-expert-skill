"""Measure two real declared world-space foot constraints with unexecuted IK/path stages listed explicitly."""
import argparse,json,math
from pathlib import Path
import numpy as np
from tools.spine_constraint import solve
from tools.spine_inheritance_case import BONE_FIELDS,dataset
def audit(path):
    # This validates the tagged source object's exact Git blob and the unedited setup projection first.
    dataset(path,'stretchyman');d=json.loads(path.read_bytes());bones=[{k:v for k,v in b.items() if k in BONE_FIELDS} for b in d['bones']]
    results=[]
    for label,root in [('as-authored',{}),('reflected-nonuniform',{'rotation':-19,'scaleX':-1.7,'scaleY':.69,'shearY':16})]:
        proj={'skeleton':{'spine':d['skeleton']['spine']},'bones':[{**b,**(root if 'parent'not in b else {})} for b in bones]}
        world,trace,events=solve(proj,d['transform']);assert not events
        def to(v):
            a,b,c,d,x,y=v;return np.array([[a,b,x],[c,d,y],[0.,0.,1.]])
        controls=[]
        for c,t in zip(d['transform'],trace):
            before=to(t['before']);after=to(t['after']);target=to(world[t['target']]);want=(target@np.array([c['x'],c['y'],1]))[:2]
            delta=float(np.max(abs(after[:2,2]-want)));x_unchanged=float(np.max(abs(after[:2,0]-before[:2,0])))
            lengths=float(np.linalg.norm(after[:2,1])-np.linalg.norm(before[:2,1]))
            def separation(m):
                ax=m[:2,0];ay=m[:2,1];return np.arctan2(ax[0]*ay[1]-ax[1]*ay[0],np.dot(ax,ay))
            signed_offset=np.sign(np.linalg.det(target[:2,:2]))*math.radians(c['shearY'])
            angle=math.remainder(separation(after)-separation(target)-signed_offset,math.tau)
            naive=np.linalg.norm(want-(target[:2,2]+np.array([c['x'],c['y']])))
            assert max(delta,x_unchanged,abs(lengths),abs(angle))<1e-9 and len(t['propagated'])>=2
            controls.append(dict(bone=t['bone'],constraint=t['constraint'],order=t['stage'],propagated=t['propagated'],translationError=float(delta),unchangedXAxisError=x_unchanged,
                yLengthDelta=lengths,yShearErrorRadians=float(angle),incorrectWorldSpaceOffsetError=float(naive)))
        results.append({'rootState':label,'constraints':controls})
    return {'sourceGitBlob':'5b897589693886f1754be18d557a19ab6c449b57','results':results,'declaredStagesNotSolved':{k:[{'name':v['name'],'order':v.get('order',0)} for v in d[k]] for k in ('ik','path')},'scope':'Actual authored world/absolute transform records and setup skeleton only. IK/path targets are not evaluated; not a reproduction of the entire commercial rig or an independently signed render.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.out.resolve()==a.source.resolve():raise ValueError('choose a separate output')
    r=audit(a.source);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2)+'\n');print(r)
