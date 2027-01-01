"""Eight-connected binary topology in pixel-centre coordinates; no inferred anatomy."""
from collections import defaultdict
import math

import numpy as np
from scipy import ndimage


def thin(mask):
    """Two parallel deletion substeps, preserving endpoints (Zhang–Suen 1984)."""
    work=np.pad(np.asarray(mask,dtype=bool),1)
    while True:
        changed=False
        for phase in (0,1):
            n,e,s,w=work[:-2,1:-1],work[1:-1,2:],work[2:,1:-1],work[1:-1,:-2]
            ring=[n,work[:-2,2:],e,work[2:,2:],s,work[2:,:-2],w,work[:-2,:-2]]
            count=np.add.reduce(ring,dtype=np.uint8)
            rise=np.add.reduce([~a & b for a,b in zip(ring,ring[1:]+ring[:1])],dtype=np.uint8)
            keep=n&e&s | e&s&w if phase==0 else n&e&w | n&s&w
            center=work[1:-1,1:-1];remove=center&(count>=2)&(count<=6)&(rise==1)&~keep
            if remove.any():
                center[remove]=False;changed=True
        if not changed:return work[1:-1,1:-1].copy()


def graph(mask):
    m=np.asarray(mask,dtype=bool)
    if m.ndim!=2 or not m.any():raise ValueError('expected nonempty 2-D foreground')
    d=ndimage.distance_transform_edt(np.pad(m,1))[1:-1,1:-1]
    s=thin(m);px=set(zip(*np.where(s)))
    if not px:raise ValueError('no reliable centreline; supply a locked anchor')
    adj={}
    for y,x in px:
        adj[y,x]=sorted((y+i,x+j) for i in (-1,0,1) for j in (-1,0,1) if (i or j) and
                        (y+i,x+j) in px and not(i and j and ((y+i,x) in px or (y,x+j) in px)))
    # Merge adjacent junction pixels; keep distinct endpoints, even for a 2-pixel component.
    nodes=[]; ids={}
    def node(group,kind):
        index=len(nodes); group=sorted(group)
        for p in group:ids[p]=index
        nodes.append({'id':index,'kind':kind,'pixels':[[int(x),int(y)] for y,x in group]})
        return index
    junction={p for p,neigh in adj.items() if len(neigh)>2}
    while junction:
        start=min(junction);junction.remove(start);todo=[start];group=[]
        while todo:
            a=todo.pop();group.append(a)
            for b in adj[a]:
                if b in junction:junction.remove(b);todo.append(b)
        node(group,'junction')
    for p in sorted(px):
        if len(adj[p])<=1:node([p],'end' if adj[p] else 'isolated')
    # A pure closed loop has no end or branching node. Add a marked seam, not a fictitious limb.
    visited=set()
    for p in sorted(px):
        if p in visited:continue
        stack=[p];component=set([p])
        while stack:
            a=stack.pop()
            for b in adj[a]:
                if b not in component:component.add(b);stack.append(b)
        visited|=component
        if not any(k in ids for k in component):node([min(component)],'loop-seam')
    edges=[];done=set()
    def key(a,b):return tuple(sorted((a,b)))
    for start,index in sorted(ids.items()):
        for p in adj[start]:
            if key(start,p) in done or (p in ids and ids[p]==index):continue
            path=[start,p];done.add(key(start,p))
            while p not in ids:
                n=next(q for q in adj[p] if q!=path[-2]);done.add(key(p,n));path.append(n);p=n
            radii=[d[pt] for pt in path];arc=sum(math.dist(a,b) for a,b in zip(path,path[1:]))
            edges.append(dict(source=index,target=ids[p],lengthPx=arc,radiusP50=float(np.median(radii)),
                              polyline=[[int(x),int(y)] for y,x in path]))
    c=ndimage.label(m,np.ones((3,3)))[1]
    holes=ndimage.label(~np.pad(m,1))[1]-1
    flags=[]
    if c>1:flags.append('multiple-components: do not silently join')
    if holes:flags.append('hole: check bridge or intended opening')
    if any(n['kind']=='junction' for n in nodes):flags.append('junction: verify branch/decoration semantics')
    return dict(connectivity='foreground8/background4; suppress diagonal graph shortcuts',components=int(c),
                holes=int(holes),nodes=nodes,edges=edges,flags=flags,semanticStatus='candidate; anatomy unverified')
