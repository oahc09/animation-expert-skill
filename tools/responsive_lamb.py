"""Render case K through the public TS signal adapter, C++ rig and original CPU character."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps
from tools.routing import ROOT
from tools.replay import executable
from tools.scene_art import landscape,lamb,oval

def render(bg,row):
    im=bg.copy()
    lamb(im,row)
    d=ImageDraw.Draw(im)
    k=im.width*.393
    def xy(name):
        x,y,_=row['joints'][name]['p'];return im.width*.485+k*x,im.height*.859-k*(y+.60)
    face=row['face'];a,b=xy('eyes')
    ink='#302a39';wool='#fff8e3'
    # Remove only eyes and mouth drawn by v1.0.0; never repaint the face silhouette or wool.
    for side,sign in [('L',1),('R',-1)]:
        cx=a+sign*k*.145
        d.rectangle((cx-.053*k,b-.058*k,cx+.053*k,b+.058*k),fill=ink)
        opening=face['eyeOpen'+side];yr=max(.006,.055*opening/.72)*k
        if opening<.13:
            d.arc((cx-.043*k,b-.020*k,cx+.043*k,b+.016*k),0,180,fill=wool,width=max(2,int(k*.009)))
        else:
            oval(d,cx,b,.043*k,yr,wool)
            px=cx+face['pupilX'+side]*.017*k;py=b-face['pupilY'+side]*.014*k
            oval(d,px,py,.019*k,yr*.58,'#181828')
            oval(d,px-.005*k,py-.21*yr,.006*k,min(.007*k,yr*.18),'white')
    x,y=xy('nose');jaw=face['mouthOpen'];wide=face['mouthWide']
    d.rectangle((x-.095*k,y+.010*k,x+.095*k,y+.069*k),fill=ink)
    if jaw>.06:
        bx=.035*k*(1+.28*wide);by=.054*k*jaw
        oval(d,x,y+.049*k,bx,by,'#d79186')
        if jaw>.35:oval(d,x,y+.052*k,bx*.67,by*.55,'#5a3446')
    else:
        for side in (-1,1):
            cx=x+side*.037*k
            d.arc((cx-.037*k,y-.012*k,cx+.037*k,y+.05*k),0,180,fill='#f7c5a9',width=max(2,int(k*.011)))
    return im

def run(out):
    if out.exists():raise FileExistsError('choose a fresh K output')
    controls=subprocess.check_output(['node','adapters/web/responsive-lamb.mjs'],cwd=ROOT)
    rows=json.loads(subprocess.check_output([str(executable()),'responsive','42','cases/lamb.json','none'],input=controls,cwd=ROOT))
    delivered=[(r['i'],k)for r in rows for k in r['events']]
    if [v for _,v in delivered]!=['beat','blow','touch']:raise ValueError('unexpected native replay events: '+str(delivered))
    indices=[(0,'Neutral'),(28,'Left wink'),(54,'Speak + gaze'),(61,'Onset bounce'),(next(i for i,v in delivered if v=='blow'),'Blow: ears'),(125,'Touch fallback'),(138,'Right wink'),(184,'Return to rest')]
    out.mkdir(parents=True);bg=landscape('B',42)
    strip=Image.new('RGB',(4*170,2*190),'#142333');d=ImageDraw.Draw(strip);info=[]
    for j,(i,title) in enumerate(indices):
        row=rows[i];im=render(bg,row);name=f'{i:03d}.png';im.save(out/name)
        thumb=ImageOps.contain(im.crop((105,285,665,845)).convert('RGB'),(165,160),Image.Resampling.LANCZOS)
        x,y=(j%4)*170,(j//4)*190;strip.paste(thumb,(x+(170-thumb.width)//2,y));d.text((x+5,y+166),title,fill='#eff4d9')
        info.append(dict(i=i,t=row['t'],file=name,title=title,eyeOpenL=row['face']['eyeOpenL'],eyeOpenR=row['face']['eyeOpenR'],mouth=row['face']['mouthOpen'],ear=row['ear'],leftTip=row['joints']['tipL']['p'],sha256Pixels=hashlib.sha256(im.tobytes()).hexdigest()))
    if not (info[1]['eyeOpenL']<.05 and info[1]['eyeOpenR']>.70 and info[2]['mouth']>.7 and info[6]['eyeOpenR']<.05):raise ValueError('face channel did not reach authored pose')
    strip.save(out/'contact.webp',quality=90,method=4)
    summary={'case':'K','path':'TS AudioFeatures/SignalBus/FaceMixer → C++ Rig2D → CPU raster','frameCount':len(rows),'rawCapture':False,'physical':False,'actuation':delivered,'captures':info}
    (out/'manifest.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n','utf8')
    print('K:',len(rows),'derived frames,',len(info),'rendered checkpoints;',delivered)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--out',type=Path,required=True);run(cli.parse_args().out)
