"""Fit an editable, named 2-D rig to a real silhouette graph; never invent an occluded limb."""
from copy import deepcopy

import numpy as np
from scipy.optimize import linear_sum_assignment
from tools.silhouette import graph


def validate(tree):
    ids={n['id']:n for n in tree}
    if not ids or len(ids)!=len(tree) or sum(n['parent'] is None for n in tree)!=1:
        raise ValueError('expected one declared root and unique joint IDs')
    for name,n in ids.items():
        if not isinstance(name,str) or not name or np.shape(n['xy'])!=(2,) or not np.isfinite(n['xy']).all():
            raise ValueError('joint needs a stable name and finite 2-D centre')
        path=set()
        while name is not None:
            if name in path or name not in ids: raise ValueError('cycle or unresolved parent')
            path.add(name)
            parent=ids[name]['parent']
            if parent in ids and np.linalg.norm(np.subtract(ids[name]['xy'],ids[parent]['xy']))<1e-6:
                raise ValueError('zero-length deform bone')
            name=parent
    return ids


def edit(tree,overrides):
    """Validate atomically; only incident segment heads/tails change in this 2-D bind space."""
    out=deepcopy(tree); ids=validate(out);dirty=set()
    for name,point in overrides.items():
        if name not in ids: raise ValueError('unknown joint')
        if 'xy' in ids[name].get('locks',[]):raise ValueError('locked centre')
        ids[name]['xy']=list(point)
        if ids[name]['parent'] is not None:dirty.add(name)
        dirty.update(n['id'] for n in out if n['parent']==name)
    validate(out)
    return out,sorted(dirty)


def compact_junctions(raw):
    """Contract a short junction-to-junction digital edge only inside its own surrounding radius.
    Do not prune ends: a small finger or scarf tip may be real. Preserve source node IDs.
    """
    nodes=raw['nodes'];parents=list(range(len(nodes)))
    def root(i):
        while parents[i]!=i:i=parents[i]
        return i
    for e in raw['edges']:
        a,b=e['source'],e['target']
        if a!=b and nodes[a]['kind']==nodes[b]['kind']=='junction' and e['lengthPx']<=e['radiusP50']:
            parents[root(b)]=root(a)
    groups={}
    for i in range(len(nodes)):groups.setdefault(root(i),[]).append(i)
    ids={old:new for new,members in enumerate(groups.values()) for old in members}
    reduced=[dict(id=j,kind=nodes[members[0]]['kind'],sourceIDs=members,
                  pixels=sum((nodes[i]['pixels'] for i in members),[])) for j,members in enumerate(groups.values())]
    edges=[dict(e,source=ids[e['source']],target=ids[e['target']]) for e in raw['edges'] if ids[e['source']]!=ids[e['target']] or e['source']==e['target']]
    return dict(raw,nodes=reduced,edges=edges)


def embed(mask,template):
    """Template positions are learned/author-specified rest priors; the target itself has no labels.
    A unique graph matching is not guaranteed (especially symmetric poses). Flag rather than rewire.
    """
    validate(template)
    m=np.asarray(mask,dtype=bool);g=compact_junctions(graph(m)); yy,xx=np.where(m)
    lo=np.array([xx.min(),yy.min()]);extent=np.array([np.ptp(xx),np.ptp(yy)])
    diagonal=float(np.linalg.norm(extent))
    rejected=lambda reason:dict(status='REVIEW',reason=reason,nodes=[],geometry=g)
    if g['components']!=1 or g['holes'] or diagonal==0:return rejected('disconnected, cyclic silhouette or no extent')
    pos=np.array([np.mean(n['pixels'],axis=0) for n in g['nodes']]);degree=np.zeros(len(pos),int)
    adj=set()
    for e in g['edges']:
        i,j=e['source'],e['target'];adj.add(tuple(sorted((i,j))));degree[[i,j]]+=1
    if len(pos)!=len(template):return rejected('node cardinality differs; preserve attachments and occluded branches for review')
    ids={n['id']:i for i,n in enumerate(template)}
    target=set(tuple(sorted((ids[n['id']],ids[n['parent']]))) for n in template if n['parent'] is not None)
    required=np.array([sum(i in e for e in target) for i in range(len(template))])
    prior=lo+np.array([n['xy'] for n in template])*extent
    cost=np.linalg.norm(prior[:,None,:]-pos[None,:,:],axis=2)/diagonal
    cost+=100*(required[:,None]!=degree[None,:])
    rows,cols=linear_sum_assignment(cost)
    if (cost[rows,cols]>.30).any():return rejected('degree/position assignment unclear')
    mapping=dict(zip(rows,cols));remapped={tuple(sorted((mapping[i],mapping[j]))) for i,j in target}
    if remapped!=adj:return rejected('observed connections disagree with template; do not weld')
    out=[]; baseline=[]
    for i,n in enumerate(template):
        out.append(dict(id=n['id'],parent=n['parent'],xy=pos[mapping[i]].tolist(),locks=list(n.get('locks',[]))))
        baseline.append(dict(id=n['id'],parent=n['parent'],xy=prior[i].tolist()))
    validate(out)
    return dict(status='CANDIDATE',nodes=out,baseline=baseline,geometry=g,diagonal=diagonal,
                coordinates='pixel centres; x right/y down',method='8-connected skeleton and degree-constrained template assignment')


def run_cli(args):
    import hashlib,json
    from PIL import Image
    if args.out.resolve() in {args.mask.resolve(),args.template.resolve()}:raise ValueError('output must differ from inputs')
    with Image.open(args.mask) as im:
        if im.mode not in ('L','RGBA'):raise ValueError('use explicit alpha or grayscale mask')
        m=np.asarray(im.getchannel('A') if im.mode=='RGBA' else im)>=128
    result=embed(m,json.loads(args.template.read_text()))
    result['inputSHA256']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.mask,args.template)}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    return 0 if result['status']=='CANDIDATE' else 3
