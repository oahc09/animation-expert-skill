"""Render a new, redistributable two-slot fixture. Never draw proprietary sample geometry."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.linked_meshes import resolve,SlotTimeline
F=Path(__file__).resolve().parents[1]/'fixtures/wardrobe/linked-ribbon.json'
TIMES=[0,100,200,300,400,500]
def render(player,t):
    state=player.seek(t);im=Image.new('RGB',(126,116),'#202935');d=ImageDraw.Draw(im)
    pal={'amber':['#f2b260','#ce8448','#a56648'],'teal':['#56b6b9','#379da0','#397d84'],'fold':['#b0aecf','#8b83b9','#746896'],'ribbon':['#e9c09b','#c89279','#b07c70'],'pin':['#f5e78b','#f2d062']}
    for name in player.order:
        s=player.layers[name];a=s.attachment
        if a is None:continue
        colors=pal[a.key[-1]];xy=list(zip(*[iter(s.positions())]*2));tri=a.geometry.triangles
        for j in range(0,len(tri),3):d.polygon([xy[idx] for idx in tri[j:j+3]],fill=colors[(j//3)%len(colors)])
    return im,state
def difference(a,b):return int(np.any(np.asarray(a)!=np.asarray(b),axis=2).sum())
def run(out):
    doc=json.loads(F.read_bytes());assets,_=resolve(doc['asset']);player=SlotTimeline(assets,doc['setup'],doc['frames']);ims=[];states=[];digests=[]
    for t in TIMES:
        im,state=render(player,t);ims.append(im);states.append(state);digests.append(hashlib.sha256(im.tobytes()).hexdigest())
    labels=['amber setup','authored FFD','teal + z swap','new owner clears','hidden','restored pin']
    expected=[('amber',0,'badge'),('amber',14,'badge'),('teal',14,'cloth'),('fold',0,'cloth'),(None,0,'cloth'),('ribbon',0,'badge')]
    for state,(name,n,last) in zip(states,expected):
        s=state['cloth'];assert (s['attachment'][-1] if s else None)==name and (len(s['offsets']) if s else 0)==n and list(state)[-1]==last
    assert len(set(digests))==6
    panel=Image.new('RGB',(378,280),'#202935');d=ImageDraw.Draw(panel)
    for i,(im,label) in enumerate(zip(ims,labels)):
        x,y=i%3*126,i//3*140;panel.paste(im,(x,y));d.text((x+3,y+118),label,fill='#e8edf0')
    out.mkdir(exist_ok=True,parents=True);panel.save(out/'states.webp',lossless=True)
    # The holdout rendered with the WRONG root-owner rule keeps the same material, triangles and order.
    import dataclasses
    fake={k:dataclasses.replace(a,owner=a.source) for k,a in assets.items()}
    wrong=SlotTimeline(fake,doc['setup'],doc['frames']);bad,_=render(wrong,300);delta=difference(bad,ims[3]);assert delta>200
    checked=0
    for first in [0,98,100,200,301,498,550]:
        for t in TIMES:
            player.seek(first);im,_=render(player,t);assert im.tobytes()==ims[TIMES.index(t)].tobytes();checked+=1
    r={'fixture':str(F.relative_to(F.parents[2])),'format':'original flat-color CPU; independent of source artwork','timesUs':TIMES,'stateRGB':digests,
       'wrongUltimateOwnerChangedPixelsAt300':delta,'canvasPixels':126*116,'directAndReverseSeekMatches':checked,
       'adjacentChangedPixels':[difference(a,b) for a,b in zip(ims,ims[1:])]}
    (out/'visual.json').write_text(json.dumps(r,indent=2)+'\n');return r
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);print(run(p.parse_args().out))
