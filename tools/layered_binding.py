"""Authored layered mini-lamb and adversarial two-limb calibration. No network or ML."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

from tools.planar_binding import raster_mesh

def prepare(doc):
    rows=doc['grid'];layers=doc['layers']
    if not rows or not isinstance(rows[0],str) or not rows[0] or any(not isinstance(s,str) or len(s)!=len(rows[0]) for s in rows):
        raise ValueError('nonrectangular character grid')
    tags=np.array([list(s) for s in rows])
    unique=set(tags.ravel())-{'.'}
    if set(layers)!=unique:raise ValueError('unregistered or unused layer')
    ids=[r['id'] for r in layers.values()]
    if len(set(ids))!=len(ids):raise ValueError('nonunique layer ids')
    parents={r['id']:r['parent'] for r in layers.values()}
    if sum(p is None for p in parents.values())!=1:raise ValueError('expected one semantic root')
    for name in ids:
        path=set()
        while name is not None:
            if name not in parents or name in path:raise ValueError('missing or cyclic semantic parent')
            path.add(name);name=parents[name]
    return tags, tags!='.'

def audit(m):
    padded=np.pad(m,1)
    parts=ndimage.label(padded,structure=np.ones((3,3)))[1]
    bg=ndimage.label(~padded)[1]
    d=ndimage.distance_transform_edt(padded)
    return dict(components8=int(parts),holes4=int(bg-1),pixels=int(m.sum()),maxInteriorRadiusPx=float(d.max()))

def skeleton(doc,tags):
    # Candidate only: authored layers supply meaning, not ground truth joint positions.
    centers={}; result=[]
    for key,layer in doc['layers'].items():
        yy,xx=np.where(tags==key)
        centers[layer['id']]=np.array([xx.mean()+.5,yy.mean()+.5])
    for key,layer in doc['layers'].items():
        name,parent=layer['id'],layer['parent'];p=centers[name]
        if parent:
            # Anchor on the nearest child pixel to parent's centroid. Tip farthest from root.
            yy,xx=np.where(tags==key);xy=np.column_stack([xx,yy])+.5
            head=xy[np.argmin(np.linalg.norm(xy-centers[parent],axis=1))]
            tail=xy[np.argmax(np.linalg.norm(xy-head,axis=1))]
            if np.allclose(head,tail):raise ValueError(f'{name}: ambiguous single-pixel deform bone')
        else:
            head=p;tail=p; # virtual root only; never participates as a zero-length deform bone
        result.append(dict(id=name,parent=parent,head=head.tolist(),tail=tail.tolist(),sourceLayer=key,
                           virtual=parent is None,coordinateSystem='pixels/y-down',lockedFields=['id','parent'],
                           evidence='authored-layer/centroid-distance; rotation center not independently labeled'))
    return result

def get_handles(doc,tags,mesh):
    ids={tuple(p):i for i,p in enumerate(mesh.points)}
    bind=doc['handles']
    try:
        a,b=([ids[tuple(k)] for k in bind[name]] for name in ('moving','fixed'))
    except KeyError as err:raise ValueError('anchor outside mesh: '+str(err)) from err
    a,b=mesh.controls(a,b)
    hold=set()
    for y,x in np.argwhere(tags==bind['fixedRegion']):
        hold.update(ids[p] for p in ((x,y),(x+1,y),(x+1,y+1),(x,y+1)))
    if not hold:raise ValueError('no holdout region')
    return a,b,np.asarray(bind['pivot'],dtype=float),np.array(sorted(hold))

def run(args):
    if getattr(args,'input_mask',None):
        from io import BytesIO
        from PIL import Image
        from tools.silhouette import graph
        if args.input or args.input_mask.resolve()==args.out.resolve():raise ValueError('choose one input and a separate output')
        raw=args.input_mask.read_bytes()
        with Image.open(BytesIO(raw)) as im:
            if im.mode=='RGBA': alpha=np.asarray(im.getchannel('A'))
            elif im.mode=='L': alpha=np.asarray(im)
            else: raise ValueError('supply an explicit alpha channel (RGBA) or a grayscale mask (L)')
        result={'sourceSHA256':hashlib.sha256(raw).hexdigest(),'coordinates':'pixel centres, x right / y down',
                'thresholds':{}}
        for t in (64,128,192):
            binary=alpha>=t
            result['thresholds'][t]=graph(binary) if binary.any() else {'status':'EMPTY'}
        if result['thresholds'][128].get('status')=='EMPTY':raise ValueError('empty silhouette at working threshold')
        result['scope']='topological centreline; label segment or lock anchors before deforming a character'
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
        return 0
    source=args.input or Path('fixtures/binding/lamb.json')
    if source.resolve()==args.out.resolve():raise ValueError('output would overwrite input')
    raw=source.read_bytes();doc=json.loads(raw);tags,mask=prepare(doc)
    result={'sourceSHA256':hashlib.sha256(raw).hexdigest(),'source':str(source),'command':args.command}
    if args.command=='inspect-mask':
        result['mask']=audit(mask);result['perLayer']={k:audit(tags==k) for k in doc['layers']}
    elif args.command=='propose-rig':
        result.update(bones=skeleton(doc,tags),scope='layer-assisted candidates only; manual joint review required')
    else:
        mesh=raster_mesh(mask);ma,fi,pivot,hold=get_handles(doc,tags,mesh)
        methods=args.methods.split(',')
        if len(methods)!=len(set(methods)) or args.command=='bake-correctives' and 'bbw' not in methods:
            raise ValueError('methods must be unique; baking requires bbw')
        ws={name:mesh.weights(ma,fi,name) for name in methods}
        result.update(vertices=mesh.points.tolist(),faces=mesh.faces.tolist(),units='source pixels',
                      handleIndices={'moving':ma.tolist(),'fixed':fi.tolist()},pivot=pivot.tolist())
        if args.command=='solve-weights':
            result['movingWeights']={name:w.tolist() for name,w in ws.items()}
            result['fixedWeights']='1 - movingWeights'
        else:
            angles=[float(x) for x in args.angles.split(',')]
            if not all(np.isfinite(angles)):raise ValueError('nonfinite angle')
            rows=[]
            for deg in angles:
                for name,w in ws.items():
                    posed=mesh.pose(w,pivot,deg)
                    rows.append(dict(deg=deg,method=name,**mesh.metrics(posed,hold)))
                    if name=='bbw':
                        correct=mesh.arap(posed,np.r_[ma,fi])
                        entry=dict(deg=deg,method='bbw+arap',**mesh.metrics(correct,hold))
                        rows.append(entry)
                        if args.command=='bake-correctives':
                            from tools.planar_deform import surface, path_min_area_ratio
                            check=surface(mesh,correct);interval=path_min_area_ratio(mesh,correct)
                            good=not check['nonpositiveFaces'] and not check['overlapPairs'] and interval>1e-10
                            entry['postSkinOffsets']=(correct-posed).tolist() if good else None
                            entry['bakeStatus']='CANDIDATE' if good else 'REJECTED_GEOMETRY'
                            entry['overlappingFaces']=check['overlapPairs'];entry['pathMinAreaRatio']=interval
            result.update(samples=rows,limitations='Sweeps report local areas. Baking also checks static triangle overlap and the minimum oriented area along the linear step, not continuous inter-face collision.')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    return 0
