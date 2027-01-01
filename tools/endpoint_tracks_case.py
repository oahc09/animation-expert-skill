"""Fixture generator and scorer only. The offline editor receives RGB frames + two 2D endpoint arrays, never mesh IDs."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageDraw
from tools.endpoint_video_tracks import link
from tools.confirmed_tracks import ConfirmedTracks
from tools.robot_raster import RobotRaster
from tools.visible_tracks import gray,patch
from tools.visible_tracks_case import observation_frames,surface_ray,vertices,error_summary

def observed(pts,tri,bary,v,z,fn):
    coords=np.einsum('ni,nij->nj',bary,v[tri]);vis=[]
    for j,q in enumerate(coords):
        _,_,near=surface_ray(v,z,q)
        vis.append(bool(near is not None and 0<=q[0]<384 and 0<=q[1]<318 and not(13<=fn<=17 and 82<=q[0]<303) and abs(near-np.dot(bary[j],z[tri[j]]))<1e-7))
    return coords,vis

def assess(asset,clip,out):
    r=RobotRaster(asset,384,318);cam=[43,189,267];ids=observation_frames(len(r.mm[clip]));rng=np.random.default_rng(39);bg=np.repeat(rng.integers(29,97,size=(r.h+16,r.w+40,1),dtype='uint8'),3,axis=2)
    frames=[];geometry=[]
    for f in ids:
        dx=int(round(9*np.sin((f-2)*.15)));dy=int(round(3*np.sin((f-2)*.16)));c=[43,189+dx,267+dy]
        im,mask=r.frame(clip,f,camera=c);im[mask<0]=bg[7-dy:7-dy+r.h,18-dx:18-dx+r.w][mask<0]
        if 13<=f<=17:im[:,82:303]=(18,26,34);mask[:,82:303]=-1
        v,n,z=vertices(r,clip,f,c);geometry.append((v,z));frames.append(im)
        if f==ids[0]:m0=mask.copy();n0=n
    p0=[];parts=[];tri=[];bary=[];g=gray(frames[0]);v,z=geometry[0]
    for label,allowed in [('head',[13]),('torso',[7]),('hands',[72,73])]:
        m=(np.isin(n0[m0.clip(0)],allowed)&(m0>=0)).astype('uint8')*255;corners=cv2.goodFeaturesToTrack(g,60,.01,5,mask=m)
        for xy in (corners[:,0] if corners is not None else []):
            x,y=xy.astype(int);s=v[m0[y,x]];a,b,c=s
            if abs(np.linalg.det(np.column_stack([a-c,b-c])))<.5:continue
            fi,uv,_=surface_ray(v,z,xy);mark=patch(g,xy,6)
            if fi is None or n0[fi] not in allowed or uv.min()<-.15 or mark is None or mark.std()<8:continue
            p0.append(xy);parts.append(label);tri.append(fi);bary.append(uv)
            if parts.count(label)>=8:break
    if any(parts.count(p)<3 for p in ['head','torso','hands']):raise ValueError('insufficient initial landmarks')
    gt=[observed(p0,tri,bary,*geo,f) for geo,f in zip(geometry,ids)]
    end=[np.rint(q).tolist() if visible else None for q,visible in zip(*gt[-1])]
    # Deliberately supply author-equivalent visible, rounded LAST pins. This is a best-case guided calibration, not a claim of automatic rediscovery.
    pred=link(frames,p0,end);consensus=link(frames,p0,end,'consensus');base=ConfirmedTracks(frames[0],p0)
    first=[dict(xy=p.tolist(),source='locked-input') for p in p0]
    unassisted=[first]+[base.update(im) for im in frames[1:]]
    results={};binned={}
    for label,rr in [('unassisted-first-only',unassisted),('two-locked-endpoints',pred),('two-locked-consensus',consensus)]:
        rows=[];emits=[]
        for f,(targets,truth),obs in zip(ids,gt,rr):
            for j,(q,ok,row) in enumerate(zip(targets,truth,obs)):
                if f in (ids[0],ids[-1]):continue
                outxy=row['xy'];err=float(np.linalg.norm(np.array(outxy)-q)) if outxy is not None and ok else None
                rows.append((f,parts[j],ok,outxy is not None,err))
                if label=='two-locked-consensus':emits.append(dict(frame=f,part=parts[j],anchor=j,xy=outxy,source=row['source']))
        def summary(rs):
            known=[e for _,_,ok,emit,e in rs if ok and emit];med,p95=error_summary(known)
            return dict(allPoints=len(rs),visible=sum(ok for _,_,ok,_,_ in rs),knownVisible=len(known),invisibleEmitted=sum(1 for _,_,ok,emit,_ in rs if not ok and emit),medianPx=med,p95Px=p95)
        results[label]=dict(interior=summary(rows),afterOcclusion=summary([q for q in rows if q[0]>=18]),fullOccluder=summary([q for q in rows if 13<=q[0]<=17]),layers={p:summary([q for q in rows if q[0]>=18 and q[1]==p]) for p in ('head','torso','hands')})
        if emits:binned=emits
    out.mkdir(parents=True,exist_ok=False);(out/'editable-tracks.json').write_text(json.dumps(dict(first=[p.tolist() for p in p0],last=end,sourceFrames=ids,interior=binned,locksExcludedFromScore=True),separators=(',',':'))+'\n')
    cropFrames=[ids[0],13,18,(18+ids[-1])//2,ids[-1]-1,ids[-1]];sheet=Image.new('RGB',(3*240,2*221),'#21353b')
    for k,fn in enumerate(cropFrames):
        i=ids.index(fn);im=Image.fromarray(frames[i]);draw=ImageDraw.Draw(im);targets,vis=gt[i]
        for j,(xy,ok) in enumerate(zip(targets,vis)):
            if ok:
                a,b=xy;draw.ellipse((a-3,b-3,a+3,b+3),outline='#ffd48d')
            p=consensus[i][j]['xy']
            if p is not None:
                a,b=p;draw.ellipse((a-1,b-1,a+1,b+1),fill='#16ffcb')
        x=(k%3)*240;y=(k//3)*221;sheet.paste(im.resize((240,199),Image.Resampling.LANCZOS),(x,y));ImageDraw.Draw(sheet).text((x+4,y+201),f'{clip} source {fn}'+(' (supplied lock)' if i in (0,len(ids)-1) else ''),fill='white')
    sheet.save(out/'six-frames.webp',lossless=True)
    report=dict(clip=clip,sourceSHA256=hashlib.sha256(asset.read_bytes()).hexdigest(),frames=ids,firstPins=len(p0),lastPins=sum(p is not None for p in end),heldoutScoring=[18,ids[-1]-1],lockSource='score generator simulates a correctly labeled visible last frame, rounded to whole pixels; guided upper-bound, not human input or inference',results=results);(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(clip,report['lastPins'],*(s['afterOcclusion'] for s in results.values()),flush=True)
if __name__=='__main__':
    cv2.setNumThreads(1);p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--clips',default='Dance,Wave,Walking,Running');a=p.parse_args()
    for c in a.clips.split(','):assess(a.asset,c,a.out/c)
