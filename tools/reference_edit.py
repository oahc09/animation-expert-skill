"""Case E: camera compensation, observe/abstain and edit an owned two-layer clip.
Input discovery takes two first-frame rectangles; it never receives author motion.
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicHermiteSpline
from scipy.optimize import least_squares

W,H=384,160
N=61

def original():
    rng=np.random.default_rng(983)
    bg=Image.new('RGB',(W,H),'#112337');d=ImageDraw.Draw(bg)
    for y in range(H):
        d.line((0,y,W,y),fill=(12+int(10*y/H),28+int(14*y/H),47+int(15*y/H)))
    for x,y,r in zip(rng.integers(0,W,560),rng.integers(0,H,560),rng.integers(1,4,560)):
        color=(82,128,146) if r>1 else (40,78,98);d.ellipse((int(x),int(y),int(x+r),int(y+r)),fill=color)
    for start in [-20,152,274]:
        d.line([(start+q,128+int(6*math.sin(q*.045))) for q in range(100)],fill='#315164',width=2)
    craft=Image.new('RGBA',(54,40));s=ImageDraw.Draw(craft)
    s.polygon([(1,23),(13,17),(24,6),(43,12),(53,19),(42,29),(17,35)],fill='#5ac8b1')
    s.polygon([(1,23),(16,25),(46,19),(53,19),(42,29),(17,35)],fill='#33728c')
    s.polygon([(13,17),(24,6),(39,10),(28,16)],fill='#cce1a1')
    s.polygon([(13,19),(20,16),(19,22)],fill='#e6efc6')
    for x,y,r in [(24,19,2),(31,17,2),(37,16,2),(18,27,1),(29,24,1)]:s.ellipse((x-r,y-r,x+r,y+r),fill='#213b58')
    return bg,craft

def truth(n):
    return (int(round(200*n/(N-1))),int(round(11*math.sin(1.65*math.pi*n/(N-1)))),int(round(5*math.sin(1.8*math.pi*n/(N-1)))))
def image_for(n,bg,craft,hidden=False):
    dx,cx,cy=truth(n)
    bg_array=cv2.warpAffine(np.array(bg),np.float32([[1,0,cx],[0,1,cy]]),(W,H),borderMode=cv2.BORDER_REFLECT_101)
    im=Image.fromarray(bg_array)
    if not hidden:im.paste(craft,(32+dx+cx,73+cy),craft)
    return im

def locate(gray,template,region,threshold=.86):
    if min(template.shape)<4 or float(template.std())<4:return None,'low-texture',0.
    x,y,w,h=region;area=gray[y:y+h,x:x+w];m=cv2.matchTemplate(area,template,cv2.TM_CCOEFF_NORMED)
    _,v,_,(px,py)=cv2.minMaxLoc(m)
    masked=m.copy();masked[max(0,py-3):py+4,max(0,px-3):px+4]=-2
    runner=float(masked.max())
    if v<threshold:return None,'hidden-or-changed',float(v)
    if v-runner<.035:return None,'ambiguous',float(v)
    return np.array([px+x,py+y],float),'observed',float(v)
def observe(frames,timestamps,bg_rect=(82,18,33,23),fg_rect=(50,88,23,12)):
    if len(frames)!=len(timestamps) or not frames or any(b<=a for a,b in zip(timestamps,timestamps[1:])):raise ValueError('input times')
    src=np.asarray(frames[0].convert('L'))
    def patch(r):x,y,w,h=r;return src[y:y+h,x:x+w].copy()
    bg,fg=patch(bg_rect),patch(fg_rect);tracks=[]
    for im,t in zip(frames,timestamps):
        g=np.asarray(im.convert('L'))
        if g.shape!=src.shape:raise ValueError('input size')
        a,ar,ac=locate(g,bg,(30,0,150,64));b,br,bc=locate(g,fg,(0,52,W,86))
        cam=a-bg_rect[:2] if a is not None else None
        obs=b-fg_rect[:2]-cam if (b is not None and cam is not None) else None
        tracks.append(dict(atUs=t,xy=None if obs is None else obs.tolist(),camera=None if cam is None else cam.tolist(),
                           reason=br if a is not None else ar,score=min(ac,bc)))
    return tracks

def fit(rows,split,prior=165.):
    hits=[(r['atUs']/1e6,r['xy'][0]) for r in rows if r['xy'] is not None];arr=np.array(hits)
    if len(arr)<12:raise ValueError('unobservable clip')
    t,y=arr.T;train=t<split;hold=~train
    if min(train.sum(),hold.sum())<4:raise ValueError('insufficient contiguous holdout')
    def loss(v,idx):return float(np.sqrt(np.mean((t[idx]*v-y[idx])**2)))
    # Only read the training data during constrained parameter estimation.
    candidate=float(least_squares(lambda v:t[train]*v[0]-y[train],[prior],bounds=([0],[450]),loss='soft_l1',f_scale=.7).x[0])
    a,b=loss(prior,hold),loss(candidate,hold);accepted=b<a and np.isfinite(candidate) and abs(candidate)<=450
    return dict(prior=prior,fitted=candidate,selected=candidate if accepted else prior,accepted=bool(accepted),
                trainCount=int(train.sum()),holdoutCount=int(hold.sum()),beforeHoldoutRMSE=a,afterHoldoutRMSE=b)

def edit(keys,keep,method):
    if len(keys)!=len(keep) or not keep[0] or not keep[-1] or method not in ['spline','authored-step']:raise ValueError('edit inputs')
    data=np.array([k['xy'] for k in keys],float);ts=np.array([k['atUs'] for k in keys],float)/1e6
    fixed=np.array(keep,bool);z=ts[fixed];xy=data[fixed]
    v=np.gradient(xy,z,axis=0);interp=CubicHermiteSpline(z,xy,v,axis=0);out=[]
    for i,key in enumerate(keys):
        if fixed[i]:out.append(dict(key));continue
        p=interp(ts[i])
        if method=='authored-step':
            left=np.searchsorted(z,ts[i])-1;u=(ts[i]-z[left])/(z[left+1]-z[left]);p=p+np.array([0.,-6*math.sin(math.pi*u)**2])
        out.append(dict(atUs=key['atUs'],xy=[float(p[0]),float(p[1])]))
    return out

def run(out):
    out.mkdir(parents=True,exist_ok=True);bg,craft=original();ts=[int(round(i*1e6/(N-1))) for i in range(N)]
    original_frames=[image_for(i,bg,craft) for i in range(N)]
    clean=observe(original_frames,ts);void=observe([image_for(i,bg,craft,22<=i<29) for i in range(N)],ts)
    uniform=observe([Image.new('RGB',(W,H),'#555555')]*N,ts);assert all(r['xy'] is None for r in uniform)
    unknown=[i for i,r in enumerate(void) if r['xy'] is None];assert unknown==list(range(22,29)),unknown
    assert all(r['xy'] is not None for r in clean)
    pe=max(math.dist(r['xy'],[truth(i)[0],0]) for i,r in enumerate(clean));ce=max(math.dist(r['camera'],truth(i)[1:]) for i,r in enumerate(clean))
    assert pe<=1 and ce<=1
    tuning=fit(clean,.75);assert tuning['accepted'] and tuning['afterHoldoutRMSE']<=1
    # Negative control: training subject is half-speed while holdout is genuine. Roll back.
    bad=[dict(r,xy=[r['xy'][0]*(.5 if r['atUs']<750000 else 1),0.]) for r in clean]
    rollback=fit(bad,.75,200);assert not rollback['accepted'] and rollback['selected']==200.
    keys=[dict(atUs=t,xy=r['xy']) for r,t in zip(clean,ts)];keep=[i<=8 or i>=51 for i in range(N)]
    baseline=edit(keys,keep,'spline');edited=edit(keys,keep,'authored-step')
    assert all(keys[i]==baseline[i]==edited[i] for i,v in enumerate(keep) if v)
    data=dict(format='animation-lab.position-clip/1',units='pixels/microseconds',method='authored-step',keep=keep,keys=edited)
    clip=out/'editable-clip.json';clip.write_text(json.dumps(data,indent=2)+'\n');restored=json.loads(clip.read_text());assert restored==data
    selected=[0,15,30,45,60];compare=Image.new('RGB',(W,3*H));overlay=original_frames[30].copy()
    draw=ImageDraw.Draw(overlay);x,y=clean[30]['camera'];dx,dy=clean[30]['xy'];draw.rectangle((32+x+dx,73+y+dy,85+x+dx,112+y+dy),outline='#ffcf7a',width=2)
    compare.paste(overlay,(0,0))
    for ch,seq in enumerate([baseline,restored['keys']],1):
        v=seq[30]['xy'];im=bg.copy();im.paste(craft,(32+round(v[0]),73+round(v[1])),craft);compare.paste(im,(0,H*ch))
    compare.save(out/'comparison.png')
    # Second export is a real raster sprite strip, not another filename for the JSON.
    strip=Image.new('RGBA',(W,60*len(selected)))
    for j,i in enumerate(selected):
        d=restored['keys'][i]['xy'];strip.alpha_composite(craft,(32+round(d[0]),60*j+round(d[1])+10))
    strip.save(out/'sprite-strip.png')
    (out/'tracks.json').write_text(json.dumps(void,indent=2)+'\n')
    r=dict(input='original procedurally animated ship and camera; first-frame manual ROIs',frames=N,tuning=tuning,regressionControl=rollback,
        fullOcclusions=unknown,coverage=(N-len(unknown))/N,flatFramesRejected=N,measuredMaxPointErrorPx=pe,measuredMaxCameraErrorPx=ce,
        preserveMask='true means keep',lockedKeys=sum(keep),preservedExactly=True,midpointLibraryVsSplineY=edited[30]['xy'][1]-baseline[30]['xy'][1],
        model='NOT_RUN; interpolation and owned motion sample are not AI inference',exports=['editable-clip.json','sprite-strip.png'])
    (out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);run(p.parse_args().out)
