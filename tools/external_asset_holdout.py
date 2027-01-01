"""Two separate stages for the pinned 2027-01-01 external screenshots/rigs.
The predictor never reads source bone labels or future track labels. This is a
source-family holdout rehearsal, not a human-independent signature.
Original licensed files intentionally stay outside the repository."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, record):
    with path.open('x', encoding='utf8') as f:
        json.dump(record, f, indent=2, allow_nan=False)
        f.write('\n')


def freeze_rig(surface, out):
    import numpy as np
    from tools.human_junctions import predict as apose
    from tools.human_horizontal_pose import predict as tpose
    from tools.upright_human_sections import predict as measured
    from tools.mesh_rig_case import SPEC
    from tools.mesh_rig import fit
    t = np.array(read(surface))
    ratio = float(np.ptp(t, axis=(0, 1))[0] / np.ptp(t, axis=(0, 1))[1])
    # Historical cartoon prior is not a universal humanoid; retain even failed poses.
    rename = lambda s: s.replace('left', 'plus').replace('right', 'minus') if s else s
    tpl = [dict(id=rename(n), parent=rename(p), normalized=v) for n,p,v,_ in SPEC]
    outdata = dict(surfaceSHA256=sha(surface), triangles=len(t), shapeRatio=ratio,
                   preselected='T' if ratio >= .72 else 'A', predictions={})
    for mode, f in [('A', lambda: apose(t)), ('T', lambda: tpose(t)),
                    ('measured', lambda: measured(t)),
                    ('cartoon', lambda: fit(t, tpl, 48, align_trunk=True))]:
        try:
            row = f()
        except ValueError as e:
            row = dict(decision='REVIEW', reason=str(e), nodes=[])
        outdata['predictions'][mode] = row
    write(out, outdata)


def score_rig(predict_file, label_file, asset, out, canonical_yaw=False):
    import numpy as np
    pred = read(predict_file)
    bones = {x:(y,(np.asarray([-z[2],z[1],z[0]]) if canonical_yaw else np.asarray(z))) for x,y,z in read(label_file)}
    # Freeze the anatomical reduced convention by authored role names,
    # not by assigning whichever source joint lies nearest the prediction.
    if asset=='AGChow':
        m=dict(body='spine',chest='spine003',neck='spine004',head='Head')
        names=('thigh','shin','foot','upper_arm','forearm')
    elif asset=='OrangeJuice':
        m=dict(body='spine',chest='spine003',neck='spine004',head='spine005')
        names=('thigh','shin','foot','upper_arm','forearm')
    elif asset=='Mannequiny':
        m=dict(body='pelvis',chest='spine_02',neck='neck_01',head='head')
        names=('thigh','calf','foot','upperarm','lowerarm')
    else:
        raise ValueError('only declared author mappings are supported')
    for key,side in [('plus','L'),('minus','R')]:
        for role,name in zip(('Hip','Knee','Ankle','Arm','Elbow'),names):
            m[key+role]=name+(side.lower() if asset=='Mannequiny' else side)
    rev={v:k for k,v in m.items()};edges=set()
    for k,v in m.items():
        pa=bones[v][0]
        while pa in bones and pa not in rev:
            pa=bones[pa][0]
        if pa in rev:
            edges.add((k,rev[pa]))
    rows={}
    for mode,r in pred['predictions'].items():
        err={}
        if r['nodes']:
            diag=np.linalg.norm(np.ptp(r['worldBounds'],axis=0))
            if diag<=0:raise ValueError('invalid bounds')
            err={n['id']:float(np.linalg.norm(bones[m[n['id']]][1]-n['world'])/diag) for n in r['nodes']}
        near={k for k,v in err.items() if v<=.05}
        proposed={(n['id'],n['parent']) for n in r['nodes'] if n['parent']}
        okay=sum(a in near and b in near for a,b in edges&proposed)
        rows[mode]=dict(decision=r['decision'],reason=r.get('reason'),predicted=len(r['nodes']),
            acceptedPivots=len(near),expectedPivots=len(m),pck05=len(near)/len(m),
            f1=2*okay/(len(edges)+len(proposed)),correctSpatialEdges=okay,
            expectedEdges=len(edges),error=err)
    write(out,dict(asset=asset,predictionSHA256=sha(predict_file),labelSHA256=sha(label_file),
                   mapping=m,authoredEdges=sorted(edges),predictionRows=rows))


def split_queries(labels, out, clip):
    import numpy as np
    with np.load(labels, allow_pickle=False) as d:
        f,dims,vis = d['query_frames'],d['trajs_2d'],d['visibility']
        if dims.ndim!=3 or dims.shape[2]!=2 or vis.shape!=dims.shape[:2] or f.shape!=(dims.shape[1],):
            raise ValueError('unexpected authored track layout')
        queries = [dict(id=int(i),frame=int(k),xy=[float(v) for v in dims[k,i]]) for i,k in enumerate(f)]
        if not all(vis[k,i]>.5 for i,k in enumerate(f)):
            raise ValueError('query not visible')
    # This stage is run by the label custodian, not the prediction process.
    write(out, dict(clip=clip,expectedFrames=int(dims.shape[0]),
                    sourceSHA256=sha(labels),queries=queries))


def freeze_video(video, queries_file, out, continuous=False):
    import cv2
    from tools.visible_tracks import VisibleTracks
    from tools.track_identity import SceneIdentityTracks
    queries = read(queries_file)
    cv2.setNumThreads(1)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError('cannot decode source video')
    modes = [('legacy', VisibleTracks), ('identity', SceneIdentityTracks)]
    if continuous:
        from tools.track_continuity import ContinuousTracks
        modes.append(('continuous', ContinuousTracks))
    observers = {}
    data = {v:{q['id']:dict(rows=[],reject=None) for q in queries['queries']} for v,_ in modes}
    t = -1
    try:
        while True:
            ok,bgr = cap.read()
            if not ok:
                break
            t += 1
            rgb = cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
            for q in queries['queries']:
                i,f = q['id'],q['frame']
                if t<f:
                    continue
                for name,klass in modes:
                    seq = data[name][i]
                    if t==f:
                        try:
                            observers[name,i] = klass(rgb,[q['xy']])
                        except ValueError as e:
                            seq['reject'] = str(e)
                        row = dict(t=t,xy=q['xy'],source='query',confidence=1.)
                    elif (name,i) not in observers:
                        row = dict(t=t,xy=None,source='unknown',confidence=0.)
                    else:
                        row = dict(t=t,**observers[name,i].update(rgb)[0])
                    seq['rows'].append(row)
        if t+1!=queries['expectedFrames']:
            raise ValueError('source frame count changed')
    finally:
        cap.release()
    write(out,dict(clip=queries['clip'],videoSHA256=sha(video),
                   querySHA256=sha(queries_file),nativeSize=[int(rgb.shape[1]),int(rgb.shape[0])],
                   frames=t+1,algorithms=data))


def score_video(predict_file, label_file, out):
    import numpy as np
    pred=read(predict_file)
    with np.load(label_file,allow_pickle=False) as a:
        qf,xy,vis=a['query_frames'],a['trajs_2d'],a['visibility']>.5
    wh=np.array(pred['nativeSize'])
    if pred['frames']!=len(vis):
        raise ValueError('frame count disagrees with labels')
    result=dict(clip=pred['clip'],predictionSHA256=sha(predict_file),
                labelSHA256=sha(label_file),frames=pred['frames'],numPoints=len(qf),
                nativeSize=wh.tolist(),metrics={})
    for mode,tables in pred['algorithms'].items():
        rows=[];returns=[]
        for i,q in enumerate(qf):
            seq=tables[str(i)]['rows']
            if seq[0]['t']!=q or len(seq)!=len(vis)-q:
                raise ValueError('prediction skipped frames')
            for t,row in enumerate(seq[1:],int(q)+1):
                if row['t']!=t:
                    raise ValueError('misordered frame')
                g=bool(vis[t,i]);k=row['xy'] is not None
                err=float(np.linalg.norm(np.array(row['xy'])-xy[t,i])) if k and g else None
                scaled=float(np.linalg.norm((np.array(row['xy'])-xy[t,i])*256/wh)) if k and g else None
                r=dict(visible=g,known=k,error=err,scaled=scaled);rows.append(r)
                if g and not vis[t-1,i]:
                    returns.append(r)
        errs=[r['error'] for r in rows if r['error'] is not None]
        nv=sum(r['visible'] for r in rows);no=len(rows)-nv
        tp=sum(r['known'] and r['visible'] for r in rows);fp=sum(r['known'] and not r['visible'] for r in rows)
        j=[];delta=[]
        for tau in (1,2,4,8,16):
            hit=sum(r['scaled'] is not None and r['scaled']<tau for r in rows)
            false=sum(r['known'] and not (r['scaled'] is not None and r['scaled']<tau) for r in rows)
            j.append(hit/(nv+false) if nv+false else None);delta.append(hit/nv if nv else None)
        result['metrics'][mode]=dict(total=len(rows),visible=nv,occluded=no,
            knownVisible=tp,incorrectlyKnownOccluded=fp,missingVisible=nv-tp,
            visibleCoverage=tp/nv if nv else None,occludedFalseKnown=fp/no if no else None,
            visibilityAccuracy=(tp+no-fp)/len(rows),
            nativeErrorMean=float(np.mean(errs)) if errs else None,
            nativeErrorP95=float(np.percentile(errs,95)) if errs else None,
            avgJaccard=float(np.mean(j)) if all(v is not None for v in j) else None,
            deltaAvg=float(np.mean(delta)) if all(v is not None for v in delta) else None,
            returnAfterOcclusionCount=len(returns),returnKnown=sum(r['known'] for r in returns),
            returnWithin4native=sum(r['error'] is not None and r['error']<=4 for r in returns),
            queryRejects={k:v['reject'] for k,v in tables.items() if v['reject']})
    write(out,result)


def main():
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest='stage',required=True)
    a=s.add_parser('rig');a.add_argument('surface',type=Path)
    a=s.add_parser('score-rig');a.add_argument('predictions',type=Path);a.add_argument('labels',type=Path);a.add_argument('--asset',choices=['AGChow','Mannequiny','OrangeJuice'],required=True);a.add_argument('--canonical-yaw',action='store_true')
    a=s.add_parser('queries');a.add_argument('labels',type=Path);a.add_argument('--clip',required=True)
    a=s.add_parser('video');a.add_argument('video',type=Path);a.add_argument('queries',type=Path);a.add_argument('--continuous',action='store_true')
    a=s.add_parser('score-video');a.add_argument('predictions',type=Path);a.add_argument('labels',type=Path)
    for a in s.choices.values():a.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.stage=='rig':freeze_rig(a.surface,a.out)
    if a.stage=='score-rig':score_rig(a.predictions,a.labels,a.asset,a.out,a.canonical_yaw)
    if a.stage=='queries':split_queries(a.labels,a.out,a.clip)
    if a.stage=='video':freeze_video(a.video,a.queries,a.out,a.continuous)
    if a.stage=='score-video':score_video(a.predictions,a.labels,a.out)


if __name__=='__main__':
    main()
