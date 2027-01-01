"""Held-out scoring of sparse editable 2-D point tracks on a real animated licensed mesh."""
import argparse,json,hashlib
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
from tools.robot_raster import RobotRaster
from tools.robot_motion import SHA
from tools.visible_tracks import VisibleTracks,gray,patch,fit_visible_layer

def vertices(r,clip,i,cam):
    M=r.mm[clip][i];xy=[];node=[];depth=[]
    for n,p0,t,_,sk,morph,ix in r.pr:
        p=p0
        if morph:
            c=r.morph.get((clip,n));w=c[i] if c is not None else r.g['meshes'][r.g['nodes'][n]['mesh']].get('weights',[0.]*len(morph));p=p0+np.tensordot(w,morph,axes=1)
        if sk:
            j,inv,indices,w=sk;mat=np.einsum('ni,nikl->nkl',w,(M[j]@inv)[indices])
            q=np.einsum('nij,nj->ni',mat[:,:3,:3],p)+mat[:,:3,3]
        else:q=p@M[n,:3,:3].T+M[n,:3,3]
        pix=np.column_stack([q@r.right*cam[0]+cam[1],-(q@r.up)*cam[0]+cam[2]])
        depth.extend((q@r.eye)[t]);xy.extend(pix[t]);node.extend([n]*len(t))
    return np.array(xy),np.array(node),np.array(depth)
def surface_ray(v,z,xy):
    """Exact continuous orthographic visibility, independent of the average-depth painter and 3x3 pixel IDs."""
    a=v[:,0]-v[:,2];b=v[:,1]-v[:,2];rr=xy-v[:,2];det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    valid=abs(det)>1e-8;den=np.where(valid,det,1.)
    u=(rr[:,0]*b[:,1]-rr[:,1]*b[:,0])/den;vv=(a[:,0]*rr[:,1]-a[:,1]*rr[:,0])/den
    inside=valid&(u>=-1e-7)&(vv>=-1e-7)&(u+vv<=1+1e-7)
    depth=u*z[:,0]+vv*z[:,1]+(1-u-vv)*z[:,2]
    nearest=int(np.argmax(np.where(inside,depth,-np.inf))) if np.any(inside) else None
    if nearest is None:return None,None,None
    return nearest,np.array([u[nearest],vv[nearest],1-u[nearest]-vv[nearest]]),float(depth[nearest])

def error_summary(values):
    """Zero eligible predictions means no error statistic, not zero error or NaN."""
    if not len(values):return None,None
    return float(np.median(values)),float(np.percentile(values,95))

def observation_frames(length):
    # Real source clips need not have 34 frames. Never loop or synthesize a sample to complete a holdout.
    if length<=18:raise ValueError('not enough genuine frames for the frozen post-occlusion interval')
    return list(range(2,min(length,34)))

def run(asset,out,clip='Wave',truth='raster',profile='local',renderer='painter'):
    if renderer not in ('painter','depth') or (renderer=='depth' and truth!='ray'):raise ValueError('per-pixel depth requires continuous-ray scoring')
    cv2.setNumThreads(1);r=RobotRaster(Path(asset),384,318);frames=observation_frames(len(r.mm[clip]));cam=[43,189,267]
    rng=np.random.default_rng(39);bg=np.repeat(rng.integers(29,97,size=(r.h+16,r.w+40,1),dtype='uint8'),3,axis=2)
    def frame(f,seed_identity=False):
        # Programmed camera = synthetic evidence, subject motion exclusively source file. Independent visibility ID never fed to tracker.
        dx=int(round(9*np.sin((f-2)*.15)));dy=int(round(3*np.sin((f-2)*.16)));camera=[cam[0],cam[1]+dx,cam[2]+dy]
        v,n,z=vertices(r,clip,f,camera)
        if renderer=='depth' and not seed_identity:
            from tools.depth_tracking_fixture import render
            im,ids,_=render(r,v,z,camera)
        else:im,ids=r.frame(clip,f,camera=camera)
        texture=bg[7-dy:7-dy+r.h,18-dx:18-dx+r.w];im[ids<0]=texture[ids<0]
        if 13<=f<=17:
            # Deliberate whole-subject occluder as a deterministic negative control.
            im[:,82:303]=(18,26,34);ids[:,82:303]=-1
        return im,ids,v,n,z
    im,ids,v,n,z=frame(frames[0],seed_identity=True);g=gray(im);points=[];parts=[];fs=[];bs=[]
    # Geometrically bind first-frame manually picked corners to the visible surface FOR SCORING ONLY.
    # The tracker subsequently receives RGB frames and this single list of xy (no vertex IDs, time, hidden intervals, tags).
    for label,allowed in [('head',[13]),('torso',[7]),('hands',[72,73])]:
        mask=(np.isin(n[ids.clip(0)],allowed)&(ids>=0)).astype('uint8')*255
        pts=cv2.goodFeaturesToTrack(g,60,.01,5,mask=mask)
        for xy in pts[:,0] if pts is not None else []:
            x,y=xy.astype(int);fi=int(ids[y,x]);a,b,c=v[fi];E=np.column_stack([a-c,b-c])
            if abs(np.linalg.det(E))<.5:continue
            uv=np.linalg.solve(E,xy-c);uv=np.r_[uv,1-uv.sum()]
            if truth=='ray':
                fi,uv,_=surface_ray(v,z,xy)
                if fi is None or n[fi] not in allowed:continue
            if uv.min()<-.15 or patch(g,xy,6).std()<8:continue
            points.append(xy);parts.append(label);fs.append(fi);bs.append(uv)
            if parts.count(label)>=8:break
    if not all(parts.count(tag)>=3 for tag in ['head','torso','hands']):raise ValueError('first-frame anchor coverage invalid: '+str(parts))
    if profile not in ('local','feature','confirmed','bank','identity'):raise ValueError('unknown RGB observation profile')
    if profile=='local':backend=VisibleTracks
    elif profile=='identity':
        from tools.track_identity import SceneIdentityTracks
        backend=SceneIdentityTracks
    elif profile=='bank':
        from tools.temporal_patch_bank import PatchBank
        backend=PatchBank
    else:
        from tools.confirmed_tracks import FeatureRebind,ConfirmedTracks
        backend=FeatureRebind if profile=='feature' else ConfirmedTracks
    if renderer=='depth':im,_,_,_,_=frame(frames[0]);g=gray(im)
    tr=backend(im,points);first=g;records=[];errs=[];invisibleOut=0;goodVisible=0;visible=0;holdErr=[];camErr=[];camLost=0;seenReentry=0;hold=[];previous={};modelErr=[];witnesses=[]
    # First-frame only background anchors supplied by border ROI, independent of object geometry.
    mask=np.zeros_like(first);mask[:,:52]=255;mask[:,-52:]=255;back=cv2.goodFeaturesToTrack(first,90,.015,8,mask=mask);over=[]
    for f in frames:
        im,ids,v,n,z=frame(f);gt=np.einsum('ni,nij->nj',np.array(bs),v[fs]);g=gray(im)
        q,ok,_=cv2.calcOpticalFlowPyrLK(first,g,back,None,winSize=(21,21),maxLevel=3);delta=(q-back)[ok[:,0]>0,0]
        offset=np.median(delta,axis=0) if len(delta)>8 else None;dx=round(9*np.sin((f-2)*.15));dy=round(3*np.sin((f-2)*.16))
        if offset is None:camLost+=1
        else:camErr.append(float(np.linalg.norm(offset-[dx,dy])))
        obs=tr.update(im) if f!=frames[0] else [dict(xy=list(map(float,p)),source='observed',confidence=1.) for p in points]
        target=Image.fromarray(im);d=ImageDraw.Draw(target)
        scoring=[]
        for k,row in enumerate(obs):
            xy=gt[k];x,y=np.rint(xy).astype(int);win=ids[max(0,y-1):y+2,max(0,x-1):x+2]
            vis=bool(np.any(win==fs[k]))
            if truth=='ray':
                near,_,dnear=surface_ray(v,z,xy)
                vis=bool(near is not None and 0<=xy[0]<r.w and 0<=xy[1]<r.h and not (13<=f<=17 and 82<=xy[0]<303) and abs(dnear-float(np.dot(bs[k],z[fs[k]])))<1e-7)
            row['part']=parts[k]
            if offset is not None and row['xy'] is not None:row['cameraStabilized']=(np.array(row['xy'])-offset).tolist()
            scoring.append(vis)
            if f>=18:hold.append(dict(part=parts[k],visible=vis,emitted=row['xy'] is not None,err=float(np.linalg.norm(np.array(row['xy'])-xy)) if vis and row['xy'] is not None else None))
            if vis and f!=frames[0]:
                visible+=1
                if row['xy'] is not None:
                    goodVisible+=1;err=float(np.linalg.norm(np.array(row['xy'])-xy));errs.append(err);holdErr.append(float(np.linalg.norm(points[k]+(offset if offset is not None else 0)-xy)))
                    if f>=18 and row['source']=='reacquired':seenReentry+=1
            if row['xy'] is not None and not vis:
                invisibleOut+=1
                # A neighbouring triangle can own this pixel even though the same surface is visible.
                # Continuous orthographic ray is a second independent diagnostic, not a new pass criterion.
                nearest,weights,nearestDepth=surface_ray(v,z,xy);targetDepth=float(np.dot(bs[k],z[fs[k]]))
                witnesses.append(dict(frame=f,seed=k,referenceTriangle=fs[k],referenceNode=int(n[fs[k]]),barycentric=np.asarray(bs[k]).tolist(),imageErrorPx=float(np.linalg.norm(np.array(row['xy'])-xy)),
                    rasterNodes=sorted(set(int(n[i]) for i in win.flatten() if i>=0)),nearestRayTriangle=nearest,nearestRayNode=int(n[nearest]) if nearest is not None else None,
                    frontDepthGap=float(nearestDepth-targetDepth) if nearest is not None else None))
            if vis:d.ellipse((x-3,y-3,x+3,y+3),outline='#ffad42',width=1)
            if row['xy'] is not None:
                u,w=row['xy'];d.ellipse((u-1,w-1,u+1,w+1),fill='#38ffe0')
        layer={}
        for part in ['head','torso','hands']:
            use=[j for j,vv in enumerate(parts) if vv==part];rest=np.array(points)[use];model=fit_visible_layer(rest,[obs[j] for j in use],previous.get(part))
            if model['status']=='OBSERVED':
                previous[part]=model
                for ix,j in enumerate(use):
                    if f<18 or not scoring[j] or model['keys'][ix] is None:continue
                    if offset is None:continue
                    refPoint=gt[j]-offset;rigid=np.r_[rest[ix],1]@np.array(model['similarity']).T
                    modelErr.append(dict(layer=part,rigid=float(np.linalg.norm(rigid-refPoint)),residual=float(np.linalg.norm(model['keys'][ix]-refPoint))))
            layer[part]=model
        records.append(dict(sourceFrame=f,layers=layer,cameraOffset=None if offset is None else offset.tolist(),points=obs))
        if f in [2,8,13,16,18,23,28,frames[-1]]:over.append((f,target))
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    sheet=Image.new('RGB',(4*216,2*205),'#16232e');d=ImageDraw.Draw(sheet)
    for j,(f,img) in enumerate(over):x,y=(j%4)*216,(j//4)*205;sheet.paste(img.resize((216,179),Image.Resampling.LANCZOS),(x,y));d.text((x+5,y+185),'source frame '+str(f),fill='white')
    sheet.save(out/'overlay.webp',lossless=True);(out/'tracks.json').write_text(json.dumps(dict(space='screen px and camera-stabilized px; null means unknown',points=records),separators=(',',':'))+'\n')
    concealed=[a for a in records if 13<=a['sourceFrame']<=17]
    median_error,tail_error=error_summary(errs)
    score=dict(profile=profile,renderer=renderer,seedXY=[list(map(float,p)) for p in points],truth=truth,assetSHA256=SHA,clip=clip,frames=len(records),frozenScoringOnly=[18,frames[-1]],countsByLayer={s:parts.count(s) for s in sorted(set(parts))},cameraMedianErrorPx=error_summary(camErr)[0],cameraMaxErrorPx=float(max(camErr)) if camErr else None,cameraMissing=camLost,
        visibleGroundTruth=visible,knownVisible=goodVisible,coverage=goodVisible/max(1,visible),unknownEntireOccluder=sum(p['xy'] is None for a in concealed for p in a['points']),occluderPointCount=len(parts)*len(concealed),
        visibilityFalsePositive=invisibleOut,confirmedReacquisitions=seenReentry,medianVisibleErrorPx=median_error,p95VisibleErrorPx=tail_error,medianCameraCompensatedHoldPx=error_summary(holdErr)[0],scope='Source rig and triangle IDs for independent scoring and initial anchor stratification only, not predictions. Rigid/morph and skinned mesh + synthetic camera/occluder. Null = unsupported, no hidden joints inferred.')
    tail=[a for a in records if a['sourceFrame']>=18];score['holdoutCoverageDenominator']=len(tail)*len(parts);score['holdoutEmitted']=sum(p['xy'] is not None for a in tail for p in a['points'])
    score['heldoutLayers']={}
    score['strictFaceMissWitnesses']=witnesses
    for part in ['head','torso','hands']:
        entries=[row for row in hold if row['part']==part];val=[row['err'] for row in entries if row['err'] is not None];me=[row for row in modelErr if row['layer']==part]
        score['heldoutLayers'][part]=dict(visible=sum(r['visible'] for r in entries),knownVisible=len(val),pixelRMSE=float(np.sqrt(np.mean(np.square(val)))) if val else None,wrongVisibility=sum(r['emitted'] and not r['visible'] for r in entries),rigidVsArapKnownPointMedian={k:float(np.median([x[k] for x in me])) for k in ['rigid','residual']} if me else None)
    (out/'report.json').write_text(json.dumps(score,indent=2)+'\n');return score
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True);p.add_argument('--out',required=True);p.add_argument('--clip',default='Wave');p.add_argument('--truth',choices=['raster','ray'],default='ray');p.add_argument('--profile',choices=['local','feature','confirmed','bank','identity'],default='local');p.add_argument('--renderer',choices=['painter','depth'],default='painter');a=p.parse_args();print(run(a.asset,a.out,a.clip,a.truth,a.profile,a.renderer))
