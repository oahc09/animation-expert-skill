"""Compare unchanged and temporal RGB profiles at real clip lengths. Source geometry is isolated in scorer."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw
from tools.visible_tracks_case import run as assess
def collect(root,results,out):
    rows=[];names=['Dance','Wave','ThumbsUp','Yes','Walking'];sheet=Image.new('RGB',(400,5*122),'#203133')
    for i,name in enumerate(names):
        for j,profile in enumerate(['confirmed','bank']):
            r=results[name,profile];d=json.loads((r/'report.json').read_bytes());stats={k:d[k] for k in ('clip','profile','frames','frozenScoringOnly','knownVisible','visibleGroundTruth','holdoutCoverageDenominator','holdoutEmitted','confirmedReacquisitions','p95VisibleErrorPx','visibilityFalsePositive','unknownEntireOccluder','occluderPointCount','heldoutLayers')};rows.append(stats)
            im=Image.open(r/'overlay.webp').crop((216,205,432,384));im.thumbnail((120,100));sheet.paste(im,(j*200,i*122));p=ImageDraw.Draw(sheet);p.text((j*200+2,i*122+101),name+' '+profile,'white');p.text((j*200+121,i*122+20),str(d['holdoutEmitted'])+' keys','white');p.text((j*200+121,i*122+43),'false '+str(d['visibilityFalsePositive']),'white')
    out.mkdir(parents=True,exist_ok=True);sheet.save(out/'same-frame.webp',lossless=True);(out/'comparison.json').write_text(json.dumps(dict(input='RGB frames and first-frame seeds only; GT never passed to either tracker',initiallyUnseenForBank='Walking',warning='More coverage can make P95 and wrong visibility worse. Only export supported points. No identification of invisible joints.',rows=rows),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();v={}
    if a.out.exists():raise FileExistsError(a.out)
    for n in ['Dance','Wave','ThumbsUp','Yes','Walking']:
        for mode in ['confirmed','bank']:
            dest=a.out/(n+'-'+mode);assess(a.asset,dest,n,'ray',mode);v[n,mode]=dest
    collect(a.asset,v,a.out)
