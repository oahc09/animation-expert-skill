"""Deterministic packer for repository-authored sheep art. Also provides independent full-frame color controls."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
def source(name,shapes):
    im=Image.new('RGBA',(72,64));g=ImageDraw.Draw(im)
    for color,x,y,w,h in shapes[name]:g.rectangle((x,y,x+w-1,y+h-1),fill=color)
    return im
def make(out):
    out.mkdir(exist_ok=True,parents=True);art=json.loads((ROOT/'fixtures/wardrobe/pixel-art.json').read_bytes())
    groups=[('outfit','day-a',False,['wool','open','short','bell'],2,1),('outfit','day-b',False,['closed','knit','hood','long','wool'],1,1.5),('shared','shared',True,['spare','sharedBadge'],1,1),('local','local',False,['privateBadge'],1,1)]
    pages=[]
    for gi,(bank,key,allow,keys,scale,explicit) in enumerate(groups):
        im=Image.new('RGBA',(128,128));rects=[];px=py=1;row_height=0
        for i,name in enumerate(keys):
            orig=source(name,art) if name in art else Image.new('RGBA',(9,5),['#9768c7','#45a3bc'][gi%2])
            if name=='wool' and gi==1:orig=Image.new('RGBA',orig.size,'#aa2762')
            box=orig.getbbox();part=orig.crop(box);cw=(i+gi)%2==1
            stored=part.transpose(Image.Transpose.ROTATE_270) if cw else part
            if name=='wool' and gi==1:stored=Image.new('RGBA',(9,5),'#aa2762');orig=stored if not cw else stored.transpose(Image.Transpose.ROTATE_90);box=(0,0,*orig.size)
            if px+stored.width>127:px=1;py+=row_height+1;row_height=0
            if py+stored.height>127:raise ValueError('page capacity exceeded')
            sx,sy=px,py;im.paste(stored,(sx,sy));px+=stored.width+1;row_height=max(row_height,stored.height)
            rects.append(dict(name=name,x=sx,y=sy,width=stored.width,height=stored.height,rotated=cw,frameX=-box[0],frameY=-box[1],frameWidth=orig.width,frameHeight=orig.height))
        if gi==0:rects.append({**rects[0],'x':0,'y':0}) # intentional same-page duplicate: first one wins
        im.save(out/(key+'.png'));pages.append(dict(bank=bank,fallback=allow,explicitScale=explicit,data=dict(name=key,imagePath=key+'.png',width=128,height=128,scale=scale,SubTexture=rects)))
    queries=[[bank,k,auto] for bank in ('outfit','shared','local','not-registered') for k in (*art,'spare','sharedBadge','privateBadge','missing') for auto in (False,True)]
    doc=dict(pages=pages,queries=queries);(out/'pages.json').write_text(json.dumps(doc,indent=2)+'\n');return doc
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();make(a.out)
