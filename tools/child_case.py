"""Render the native hierarchical draw slot between scarf and foreground face; fixed parent pose while pendants advance."""
import argparse,json,math,hashlib,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageOps
from tools.replay import executable
from tools.scene_art import landscape
from tools.child_composition import prepare_lamb_layers
from tools.routing import ROOT

def run(out):
    rr=json.loads(subprocess.check_output([str(executable().parent/'child_replay')],cwd=ROOT));rows=rr.pop('rows')
    authored=json.loads(subprocess.check_output([str(executable()),'wardrobe','42','cases/lamb.json','none'],cwd=ROOT))
    frozen=next(a for a in authored if a['role']=='meadow' and a['action']=='breathe' and a['season']=='spring')
    bg=landscape('B',42);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    combine=prepare_lamb_layers(bg,frozen)
    def render(r,visible):
        def child(im,k,at):
            active=r['active'];item=next(s for s in r['draw'] if s['slot']=='pendant')
            assert item['path']=='lamb/scarf/'+active and abs(item['opacity']-.16)<1e-12
            if not visible:return
            a=1.22*math.sin(r['child']*1e-6*9);x=at[0]+k*.14*math.sin(a);y=at[1]+k*.22*math.cos(a)
            layer=Image.new('RGBA',im.size);d=ImageDraw.Draw(layer);alpha=round(item['opacity']*255);ink=(22,45,77,alpha);gold=(254,213,49,alpha)
            d.line([at,(x,y)],fill=ink,width=max(2,round(k*.015)))
            if active=='star':
                points=[(x+k*(.096 if j%2==0 else .047)*math.cos(-1.57+j*math.tau/10+a),y+k*(.096 if j%2==0 else .047)*math.sin(-1.57+j*math.tau/10+a)) for j in range(10)]
                d.polygon(points,fill=gold,outline=ink,width=2)
            else:
                radius=.10*k;d.ellipse((x-radius,y-radius,x+radius,y+radius),fill=(81,152,246,alpha),outline=ink,width=2)
                d.ellipse((x-radius*.46,y-radius*1.03,x+radius*1.01,y+radius*.56),fill=(0,0,0,0))
            im.paste(Image.alpha_composite(im.convert('RGBA'),layer))
        return combine(child).convert('RGB')
    frames=[4,10,17,21,22,67,120,130];sheet=Image.new('RGB',(4*218,2*222),'#142333');d=ImageDraw.Draw(sheet);proof=[]
    for j,t in enumerate(frames):
        r=rows[t-1];im=render(r,True);control=render(r,False);diff=np.any(np.asarray(im)!=np.asarray(control),axis=2);Y,X=np.nonzero(diff)
        if len(X)<10:raise ValueError('child hidden unexpectedly')
        assert [s['slot'] for s in r['draw']]==['body','cloth','pendant','face']
        tile=ImageOps.contain(im.crop((110,350,650,840)),(213,188));x=(j%4)*218;y=(j//4)*222
        sheet.paste(tile,(x+(218-tile.width)//2,y));d.text((x+8,y+196),f"{r['active']}: {r['child']/1e6:.3f}s / host held",fill='white')
        proof.append(dict(tick=t,active=r['active'],hostUs=r['root'],childUs=r['child'],visiblePixelCount=len(X),bbox=list(map(int,[X.min(),Y.min(),X.max(),Y.max()])),unchangedParentHash=hashlib.sha256(control.tobytes()).hexdigest(),visibleHash=hashlib.sha256(im.tobytes()).hexdigest()))
    if len({a['unchangedParentHash'] for a in proof})!=1 or len({a['visibleHash'] for a in proof})!=8:raise ValueError('clock ownership pixels not distinguishable')
    if any(len(r['events'])!=3 or r['owners']!=2 or r['events'][2].split(':')[0]!=r['draw'][2]['path'] for r in rows):raise ValueError('event sequence or ownership')
    sheet.save(out/'pendants.webp',lossless=True)
    (out/'report.json').write_text(json.dumps(dict(**rr,samples=proof,hostHoldUs=rows[-1]['root'],opacity=[.5,.4,.8],effective=.16,scope='C++ owner tick and draw-slot path, rendered over native lamb CPU pose; host backdrop is a fixed control, inherited opacity tested on pendant slot.'),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);run(p.parse_args().out)
