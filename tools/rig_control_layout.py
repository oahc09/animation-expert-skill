"""Export an explicitly authored deform/control layout as a glTF 2.0 editable scene (no unbound skin).
Control roles are supplied by the editor; a leaf is not automatically an IK target. Localized transforms are translations at rest.
"""
import argparse,json
from pathlib import Path
import numpy as np

def export(rig,layout,family):
    if rig.get('decision')!='CANDIDATE':raise ValueError('cannot export an abstained rig')
    if rig.get('priorFamily')!=family or layout.get('family')!=family:raise ValueError('authoring family must match explicitly')
    roles=layout['roles'];nodes=rig['nodes'];ids=[n['id'] for n in nodes]
    if len(ids)!=len(set(ids)) or set(ids)!=set(roles):raise ValueError('each stable ID must have exactly one explicit role')
    idx={k:i+1 for i,k in enumerate(ids)};world={n['id']:np.array(n['world'],float) for n in nodes}
    gl=[{'name':'AnimationRig','extras':{'role':'virtualRoot'},'children':[]}]
    if sum(v['role']=='deform' and v.get('parent') is None for v in roles.values())!=1:raise ValueError('exactly one deformation root required')
    for k in ids:
        role=roles[k];typ=role['role'];p=role.get('parent');extra={'stableId':k,'role':typ};coords=world[k]
        if coords.shape!=(3,) or not np.isfinite(coords).all():raise ValueError('invalid world transform')
        if typ=='control':
            if p is not None or role.get('targetFor') not in idx or roles[role['targetFor']]['role']!='deform':raise ValueError('independent control requires an existing deformation target')
            extra['targetFor']=role['targetFor']
        elif typ=='deform':
            if p is not None and (p not in idx or roles[p]['role']!='deform'):raise ValueError('invalid deformation parent')
            seen={k};a=p
            while a is not None:
                if a in seen or a not in roles:raise ValueError('unresolved deformation cycle or parent')
                seen.add(a);a=roles[a].get('parent')
            if p and np.linalg.norm(coords-world[p])<1e-8:raise ValueError('zero-length deformation bone')
        else:raise ValueError('unclassified role')
        gl.append({'name':k,'translation':(coords-(world[p] if p else 0)).tolist(),'extras':extra})
    for k in ids:gl[idx.get(roles[k].get('parent'),0)].setdefault('children',[]).append(idx[k])
    return {'asset':{'version':'2.0','generator':'animation-expert-skill editable control layout'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':gl,'extras':{'authoringFamily':family,'scope':'editable node and control layout only; no deforming mesh or solver exported'}}
def main():
    p=argparse.ArgumentParser();p.add_argument('rig',type=Path);p.add_argument('layout',type=Path);p.add_argument('--family',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    doc=export(json.loads(a.rig.read_bytes()),json.loads(a.layout.read_bytes()),a.family);a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x') as f:json.dump(doc,f,indent=2,allow_nan=False);f.write('\n')
if __name__=='__main__':main()
