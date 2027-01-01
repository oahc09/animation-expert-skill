"""A seeded diagnostic, not an oracle passed into a consumer tracker."""
import argparse,json,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from tools.visible_tracks_case import run,vertices,surface_ray
from tools.depth_tracking_fixture import render
from tools.robot_raster import RobotRaster
def audit(asset,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);r=RobotRaster(Path(asset),384,318);camera=[43,189,267];rows=[];sheet=Image.new('RGB',(768,2*346),'#17232d');pen=ImageDraw.Draw(sheet)
    for ix,f in enumerate((2,8,18,27)):
        old,ids=r.frame('Dance',f,camera=camera);v,n,z=vertices(r,'Dance',f,camera);new,newid,d=render(r,v,z,camera);c=[0]*6
        for y in range(25,300,4):
            for x in range(120,270,4):
                if ids[y,x]<0:continue
                fi,_,ref=surface_ray(v,z,np.array([x,y]));i=ids[y,x];j=newid[y,x];c[0]+=1;c[1]+=fi!=i;c[2]+=fi is None or n[fi]!=n[i];c[3]+=(fi if fi is not None else -1)!=j;c[4]+=((j>=0) if fi is None else (j<0 or n[fi]!=n[j]));c[5]+=((j>=0) if ref is None else abs(d[y,x]-ref)>1e-8)
        c=list(map(int,c));rows.append(dict(frame=f,eligible=c[0],oldFace=c[1],oldPartOrSilhouette=c[2],newFace=c[3],newPartOrSilhouette=c[4],newDepth=c[5]))
        if ix in (0,2):
            h=(ix//2)*346;sheet.paste(Image.fromarray(old),(0,h));sheet.paste(Image.fromarray(new),(384,h));pen.text((4,h+320),f'{f}  legacy centroid painter',fill='white');pen.text((388,h+320),f'{f}  closest depth at each pixel',fill='white')
    sheet.save(out/'comparison.webp',lossless=True);pairs={}
    for clip in ('Dance','Wave'):
        docs={}
        for renderer in ('painter','depth'):
            folder=out/(clip+'-'+renderer);sc=run(asset,folder,clip,'ray','local',renderer);docs[renderer]=sc
        assert docs['depth']['seedXY']==docs['painter']['seedXY'] and docs['depth']['visibleGroundTruth']==docs['painter']['visibleGroundTruth']
        make=lambda s:{k:s[k] for k in ('visibleGroundTruth','knownVisible','p95VisibleErrorPx','visibilityFalsePositive','holdoutEmitted','unknownEntireOccluder','occluderPointCount','heldoutLayers')}
        pairs[clip]={'sameSeedXY':docs['depth']['seedXY'],'referenceFrameRange':docs['depth']['frozenScoringOnly'],**{k:make(s) for k,s in docs.items()}}
    result={'assetSHA256':hashlib.sha256(Path(asset).read_bytes()).hexdigest(),'reference':'integer pixel centres in the same orthographic camera; independently evaluated continuous frontmost triangles for scoring only','sampling':'on four Dance frames: every fourth pixel within fixed grid, conditioned on nonempty legacy ID; not a claim about unsampled pixels','diagnostics':rows,'observers':pairs,'limits':'same authored asset, no new independent source; software fixture only. Unknown is not zero error. Painter retained for original historical evidence; corrected depth does not repair tracker ambiguity.'}
    (out/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();audit(a.asset,a.out)
