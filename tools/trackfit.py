"""Track a single textured subject. All coordinates are pixels, timestamps microseconds."""
from pathlib import Path
import hashlib
import json
import math

import cv2
import numpy as np


class Insufficient(ValueError):
    pass


class TrackFit:
    def __init__(self):
        self.previous = None
        self.points = self.original = None
        self.observations = []
        self.hidden = []
        self.last = -1

    def add(self, at, frame):
        if at <= self.last:
            raise ValueError('timestamps must be increasing')
        self.last = at
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.previous is None:
            points = cv2.goodFeaturesToTrack(gray,160,.02,12)
            if points is None or len(points)<12:
                raise Insufficient('纹理不足，需有稳定角点的连续片段')
            self.original = self.points = points
            self.origin = points.mean(axis=0).ravel()
            self.observations.append((at,0.,0.,1.,0.,len(points)))
            self.previous = gray
            return
        if gray.shape != self.previous.shape:
            raise ValueError('resolution changed')
        params = dict(winSize=(25,25),maxLevel=3)
        nxt,ok,err = cv2.calcOpticalFlowPyrLK(self.previous,gray,self.points,None,**params)
        back,reverse,_ = cv2.calcOpticalFlowPyrLK(gray,self.previous,nxt,None,**params)
        valid = (ok[:,0]!=0)&(reverse[:,0]!=0)&(err[:,0]<20)&(
            np.linalg.norm(back-self.points,axis=2)[:,0]<.75)
        if valid.sum()<12:
            self.hidden.append(at)
            return
        affine,mask = cv2.estimateAffinePartial2D(self.original[valid],nxt[valid],
                                                 ransacReprojThreshold=1.5)
        if affine is None or mask.sum()<12 or not np.isfinite(affine).all():
            self.hidden.append(at)
            return
        keep = np.flatnonzero(valid)[mask[:,0]!=0]
        self.original = self.original[keep]
        self.points = nxt[keep]
        self.previous = gray
        movement = affine[:,:2]@self.origin+affine[:,2]-self.origin
        self.observations.append((at,*movement,math.hypot(*affine[:,0]),
                                  math.atan2(affine[1,0],affine[0,0]),len(keep)))

    def fit(self,holdout_us):
        if self.hidden or len(self.observations)<12:
            raise Insufficient('遮挡或轨迹过短，需无遮挡的连续训练及留出区间')
        table = np.asarray(self.observations)
        t = (table[:,0]-table[0,0])/1e6
        train = table[:,0]<holdout_us
        if train.sum()<8 or (~train).sum()<4:
            raise Insufficient('需要至少 8 个训练点和 4 个连续留出点')
        xy = table[:,1:3]
        u = t/t[-1]
        models = [('linear',{},u),('smoothstep',{},u*u*(3-2*u))]
        for w in np.arange(1.,25.1,.25):
            models.append(('critical',{'omega':float(w)},1-(1+w*t)*np.exp(-w*t)))
        best = {}
        for name,params,curve in models:
            design = np.stack([np.ones_like(curve),curve],axis=1)
            coeff = np.linalg.lstsq(design[train],xy[train],rcond=None)[0]
            predicted = design@coeff
            diff = np.linalg.norm(predicted-xy,axis=1)
            loss = float(np.sqrt(np.mean(diff[train]**2)))
            if name not in best or loss<best[name]['trainRMSE']:
                best[name] = dict(model=name,params=params,offset=coeff[0].tolist(),
                                  displacement=coeff[1].tolist(),trainRMSE=loss,
                                  holdoutRMSE=float(np.sqrt(np.mean(diff[~train]**2))),
                                  predicted=predicted.tolist())
        ranked = sorted(best.values(),key=lambda r:r['trainRMSE'])
        forecast = np.array(ranked[0]['predicted'])
        for r in ranked:
            del r['predicted']
        return ranked,forecast


def synthetic(at,patch,hidden=False):
    image = np.full((1080,1920,3),(44,29,16),np.uint8)
    if not hidden:
        dx = round(at/1000000*200)
        image[380:700,690+dx:1010+dx] = patch
    return image


def overlay(path,tracker,forecast,frames,fps):
    writer = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),fps,(960,540))
    if not writer.isOpened():
        raise RuntimeError('video encoder unavailable')
    try:
        for (at,dx,dy,*_),pred,img in zip(tracker.observations,forecast,frames,strict=True):
            view = cv2.resize(img,(960,540),interpolation=cv2.INTER_AREA)
            a,b = [tuple(np.rint((tracker.origin+v)/2).astype(int)) for v in ((dx,dy),pred)]
            cv2.circle(view,a,15,(25,255,224),2,cv2.LINE_AA)
            cv2.drawMarker(view,b,(255,170,32),cv2.MARKER_CROSS,22,2)
            cv2.putText(view,f'{at/1e6:.3f} s    observed (ring)    predicted (+)',(32,52),
                        cv2.FONT_HERSHEY_SIMPLEX,.75,(239,236,224),1,cv2.LINE_AA)
            writer.write(view)
    finally:
        writer.release()


def save(out,tracker,models,forecast,cut):
    from PIL import Image, ImageDraw, ImageFont
    out.mkdir(exist_ok=True,parents=True)
    payload = dict(candidates=models,holdoutUs=str(cut),occludedUs=list(map(str,tracker.hidden)),
                   origin=tracker.origin.tolist(),trace=[])
    for (at,x,y,s,r,n),pred in zip(tracker.observations,forecast,strict=True):
        payload['trace'].append(dict(atUs=str(at),x=x,y=y,scale=s,angleRad=r,features=n,
                                     residualPx=float(np.linalg.norm([x,y]-pred))))
    (out/'fit.json').write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n','utf8')
    panel=Image.new('RGB',(840,300),'#f7fafc')
    draw=ImageDraw.Draw(panel)
    traces=payload['trace']
    start=int(traces[0]['atUs'])
    duration=int(traces[-1]['atUs'])-start
    x=lambda at:70+730*(int(at)-start)/duration
    ceiling=max(0.5,math.ceil(max(v['residualPx'] for v in traces)*10)/10)
    label=ImageFont.load_default(size=15)
    draw.rectangle((x(cut),64,800,244),fill='#e1f3f2')
    draw.text((70,19),'Tracking residual  /  px',fill='#163550',font=ImageFont.load_default(size=20))
    draw.text((x(cut),39),'Holdout',fill='#008479',font=label)
    for i in range(5):
        y=244-45*i
        draw.line((70,y,800,y),fill='#cbd9e5')
        draw.text((60,y),f'{ceiling*i/4:.3f}',fill='#405c74',anchor='rm',font=label)
        draw.text((70+730*i/4,258),f'{duration*i/4e6:.2f} s',fill='#405c74',anchor='mt',font=label)
    draw.line([(x(v['atUs']),244-180*v['residualPx']/ceiling) for v in traces],fill='#166ab3',width=3)
    panel.save(out/'residual.png')


def reconstruct(manifest,out):
    doc=json.loads(manifest.read_text('utf8'))
    if not doc.get('rights'):
        raise Insufficient('请补充片段授权来源')
    tracker=TrackFit()
    def frames():
        for item in doc['frames']:
            image=cv2.imread(str(manifest.parent/item['image']))
            if image is None:
                raise FileNotFoundError(item['image'])
            yield image
    try:
        for item,image in zip(doc['frames'],frames(),strict=True):
            tracker.add(int(item['atUs']),image)
        cut=int(doc['holdoutUs'])
        models,forecast=tracker.fit(cut)
    except Insufficient as e:
        out.mkdir(parents=True,exist_ok=True)
        (out/'fit.json').write_text(json.dumps(dict(status='BLOCKED',reason=str(e),
            occludedUs=list(map(str,tracker.hidden))),ensure_ascii=False),'utf8')
        return 3
    save(out,tracker,models,forecast,cut)
    overlay(out/'overlay.mp4',tracker,forecast,frames(),float(doc.get('previewFps',30)))
    return 0


def evaluate(out=Path('out/reconstruction')):
    rng = np.random.default_rng(42)
    patch = rng.integers(32,242,(40,40,3),dtype=np.uint8)
    patch = cv2.resize(patch,(320,320),interpolation=cv2.INTER_NEAREST)
    summary = {'seed':42,'patchSha256':hashlib.sha256(patch.tobytes()).hexdigest(),'runs':[]}
    for fps in (30,60):
        tracker=TrackFit()
        times=[round(i*1e6/fps) for i in range(fps+1)]
        for at in times:
            tracker.add(at,synthetic(at,patch))
        cut=750000
        models,pred=tracker.fit(cut)
        save(out/str(fps),tracker,models,pred,cut)
        if fps==30:
            overlay(out/'overlay.mp4',tracker,pred,(synthetic(t,patch) for t in times),fps)
        # Independent ground truth is the prescribed continuous motion, not the fitted curve.
        t=np.array(times)
        ref=np.column_stack([t/5000,np.zeros(len(t))])
        def rmse(values):
            return float(np.sqrt(np.mean(np.sum(((values-ref)[t>=cut])**2,axis=1))))
        tracked=rmse(np.asarray(tracker.observations)[:,1:3])
        held=rmse(pred)
        summary['runs'].append(dict(fps=fps,model=models[0]['model'],tracking=tracked,
                                    prediction=held,heldSamples=int((t>=cut).sum())))
        print(f'{fps} fps: tracking={tracked:.4f}px forecast={held:.4f}px')
    refused=[]
    for kind in ('plain','occluded'):
        test=TrackFit()
        try:
            for i in range(15):
                test.add(i*33333,synthetic(i*33333,patch,kind=='plain' or i>0))
            test.fit(300000)
        except Insufficient:
            refused.append(kind)
    print('refused:',refused)
    summary['refused']=refused
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n','utf8')
    return int(len(refused)!=2 or any(max(r['tracking'],r['prediction'])>1 for r in summary['runs']))
