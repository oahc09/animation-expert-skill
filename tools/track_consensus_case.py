"""Frozen comparison; all three observers receive RGB and first-frame seeds only."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw
from tools.visible_tracks_case import run as capture
from tools.robot_motion import SHA

def run(asset,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    clips=('Wave','Dance','ThumbsUp','Yes');profiles=('local','feature','confirmed')
    roles={'Wave':'development','Dance':'known failure','ThumbsUp':'held out before first feature comparison','Yes':'held out before first consensus comparison'}
    rows=[];img=Image.new('RGB',(3*256,len(clips)*125),'#11212b');d=ImageDraw.Draw(img)
    for line,name in enumerate(clips):
        for col,mode in enumerate(profiles):
            sub=out/(name+'-'+mode);v=capture(asset,sub,name,'ray',mode)
            row={k:v[k] for k in ('clip','profile','visibleGroundTruth','knownVisible','coverage','visibilityFalsePositive','medianVisibleErrorPx','p95VisibleErrorPx','holdoutEmitted','confirmedReacquisitions','heldoutLayers','unknownEntireOccluder','occluderPointCount')}
            row['partition']=roles[name];rows.append(row)
            # Show a genuine post-occluder frame at identical source time/camera for all backends.
            tile=Image.open(sub/'overlay.webp').crop((216,205,432,384));tile.thumbnail((135,110));x,y=256*col,125*line;img.paste(tile,(x,y))
            d.text((x+137,y+8),name+' '+mode,fill='white');d.text((x+137,y+29),'known '+str(row['knownVisible']),fill='white')
            d.text((x+137,y+49),'false '+str(row['visibilityFalsePositive']),fill='white');d.text((x+137,y+69),'tail '+str(row['holdoutEmitted']),fill='white')
    img.save(out/'overview.webp',lossless=True)
    report={'assetSHA256':SHA,'score':'continuous frontmost surface, fixed 32 frames, full occluder 13..17, contiguous holdout frames 18..33','columns':'xy omits rejected observations, visible-only P95 must be read with coverage and false visibility','rows':rows}
    (out/'comparison.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True);p.add_argument('--out',required=True);a=p.parse_args();run(a.asset,a.out)
