"""Independent public pair benchmark (publish derived predictions/metrics, not the source imagery).
Freeze observations prior to opening the reference flow file. Invalid flow is unscored, not evidence of occlusion.
"""
import argparse,hashlib,json,struct
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from tools.confirmed_tracks import ConfirmedTracks
from tools.visible_tracks import VisibleTracks,gray,patch
def checksum(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def observe(first,second,out,include_identity=False):
    im=[np.array(Image.open(p).convert('RGB')) for p in (first,second)]
    if im[0].shape!=im[1].shape:raise ValueError('matched RGB viewports required')
    g=gray(im[0]);mask=np.zeros_like(g);mask[9:-9,9:-9]=255
    corners=cv2.goodFeaturesToTrack(g,maxCorners=160,qualityLevel=.01,minDistance=8,mask=mask)
    xy=[v[0].tolist() for v in corners if patch(g,v[0],6) is not None and patch(g,v[0],6).std()>=7]
    if not xy:raise ValueError('not enough trackable points')
    methods={'zero-motion-control':[{'xy':p} for p in xy]}
    observers=[('online',VisibleTracks),('confirmed',ConfirmedTracks)]
    if include_identity:
        from tools.track_identity import SceneIdentityTracks
        observers.append(('identity',SceneIdentityTracks))
    for k,cls in observers:methods[k]=cls(im[0],xy).update(im[1])
    data=dict(sourceRGBSHA256=[checksum(first),checksum(second)],shape=list(g.shape),start=xy,predicted={k:[r['xy'] for r in rows] for k,rows in methods.items()})
    with out.open('x') as f:json.dump(data,f,sort_keys=True);f.write('\n')
def evaluate(pred,flow,out):
    d=json.loads(pred.read_bytes());raw=flow.read_bytes()
    if raw[:4]!=b'PIEH':raise ValueError('expected Middlebury float32 flow')
    w,h=struct.unpack('<ii',raw[4:12])
    if [h,w]!=d['shape'] or len(raw)!=12+h*w*2*4:raise ValueError('flow/reference shape mismatch')
    gt=np.frombuffer(raw,dtype='<f4',offset=12).reshape(h,w,2);X=np.array(d['start']);ix=X.astype(int)
    if np.any(ix!=X):raise ValueError('this scoring protocol requires integer input pixels')
    disp=gt[ix[:,1],ix[:,0]];known=np.isfinite(disp).all(1)&(abs(disp)<1e9).all(1)
    common=known.copy()
    for rows in d['predicted'].values():common &= np.array([p is not None for p in rows])
    methods={}
    for k,rows in d['predicted'].items():
        arr=np.array([p if p is not None else [np.nan,np.nan] for p in rows]);emitted=np.isfinite(arr).all(1);errors=np.linalg.norm(arr-X-disp,axis=1)
        def stats(mask):
            a=errors[mask];return dict(count=len(a),mean=float(a.mean()) if len(a) else None,median=float(np.median(a)) if len(a) else None,p95=float(np.percentile(a,95)) if len(a) else None,overOne=int((a>1).sum()))
        methods[k]=dict(available=stats(known&emitted),common=stats(common),unknownGTEmissions=int((~known&emitted).sum()))
    report=dict(inputPins=len(X),withGT=int(known.sum()),gtUnknown=int((~known).sum()),referenceSHA256=checksum(flow),frozenPredictionsSHA256=checksum(pred),metrics=methods)
    with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    return report
if __name__=='__main__':
    cv2.setNumThreads(1)
    p=argparse.ArgumentParser();sx=p.add_subparsers(dest='command',required=True);o=sx.add_parser('observe');o.add_argument('first',type=Path);o.add_argument('second',type=Path);o.add_argument('--out',type=Path,required=True);o.add_argument('--identity',action='store_true')
    s=sx.add_parser('score');s.add_argument('predictions',type=Path);s.add_argument('flow',type=Path);s.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.command=='observe':observe(a.first,a.second,a.out,a.identity)
    else:print(json.dumps(evaluate(a.predictions,a.flow,a.out)))
