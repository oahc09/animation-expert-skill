import argparse,json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
from tools.pixel_infill import predict
from tools.robot_raster import RobotRaster
from tools.robot_motion import SHA

def run(asset,out):
    cv2.setNumThreads(1);out.mkdir(parents=True,exist_ok=True);r=RobotRaster(asset);report=[]
    cases=[('Walking',8,2),('Walking',16,2),('WalkJump',8,2),('WalkJump',16,2),('Dance',24,3),('Dance',48,3),('Punch',12,3)]
    cameras={}
    for name in {c[0] for c in cases}:
        boxes=np.array([r.frame(name,i,boundsOnly=True) for i in range(len(r.seq[name][0]))]);lo=boxes[:,:2].min(0);hi=boxes[:,2:].max(0)
        scale=float(np.min((np.array([r.w,r.h])-16)/(hi-lo)));mid=np.array([r.w,r.h])/2-(lo+hi)*scale/2;cameras[name]=[scale,*mid]
    image=Image.new('RGB',(5*r.w,len(cases)*(r.h+19)+27),'#152532');d=ImageDraw.Draw(image)
    for j,name in enumerate(['reference/held out','copy left endpoint','linear crossfade','bidirectional DIS','flow error x4']):d.text((j*r.w+4,6),name,fill='#ffcd85')
    for k,(clip,m,step) in enumerate(cases):
        left,idsL=r.frame(clip,m-step,camera=cameras[clip]);truth,idsM=r.frame(clip,m,camera=cameras[clip]);right,idsR=r.frame(clip,m+step,camera=cameras[clip])
        for ids in (idsL,idsM,idsR):
            if (ids[[0,-1],:]>=0).any() or (ids[:,[0,-1]]>=0).any():raise ValueError(f'camera crops {clip} endpoints/holdout at {m}')
        flow,conf,info=predict(left,right);blend=np.rint((left.astype(float)+right)*.5).astype('uint8')
        roi=(idsM>=0)|(idsL>=0)|(idsR>=0)
        newly=(idsM>=0)&(~np.isin(idsM,np.unique(np.r_[np.unique(idsL),np.unique(idsR)])))
        points=dict(artistClip=clip,middle=m,gapFrames=2*step,foregroundUnion=int(roi.sum()),newTrianglePixels=int(newly.sum()),
            lowConfidenceROI=float((conf[roi]<.25).mean()),errors={})
        for name,im in [('hold',left),('blend',blend),('bidirectional',flow)]:
            err=np.abs(im.astype(float)-truth);points['errors'][name]=dict(foregroundMAE=float(err[roi].mean()),fullMAE=float(err.mean()),
                newTriangleMAE=float(err[newly].mean()) if newly.any() else None)
        report.append(points);y=27+k*(r.h+19)
        for j,im in enumerate((truth,left,blend,flow,np.minimum(np.abs(flow.astype(float)-truth)*4,255).astype('uint8'))):
            image.paste(Image.fromarray(im),(j*r.w,y))
        d.text((5,y+r.h+2),f'{clip}: frame {m}; endpoints {m-step}/{m+step}',fill='white')
    # Contact sheet is compressed for review; numerical metrics use lossless in-memory RGB.
    image.save(out/'reference-vs-interpolation.webp',quality=86,method=4)
    held,p,_=predict(left,right,.75,cut=True)
    if not np.array_equal(held,right) or p.any():raise AssertionError('hard cut generated a blended body')
    result=dict(assetSHA256=SHA,cameras=cameras,scope='artist-authored glTF poses, 3,237 actual indexed triangles; orthographic CPU flat shading and depth sorting; not PBR or physical GPU',
      input='only two rendered RGB8 endpoints per prediction. Exact center independently evaluated from source channels; ground truth/triangle IDs not visible to estimator.',
      visibility='newTrianglePixels only counts face IDs seen in the middle but never present anywhere in either endpoint; not a per-pixel occlusion oracle.',
      cut='explicit cut holds nearest adjacent frame, no inferred mask or skeleton',rows=report)
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();r=run(a.asset,a.out);print([(c['artistClip'],{k:round(v['foregroundMAE'],2) for k,v in c['errors'].items()}) for c in r['rows']])
