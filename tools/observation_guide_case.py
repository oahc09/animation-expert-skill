"""Connect frozen RGB measurements to editing, glTF export, and independent player sampling."""
import argparse,json,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.observation_guide import rebuild,design_fill,save
from tools.robot_raster import RobotRaster
def read(p):return json.loads(p.read_bytes())
def run(endpoint,tracked,asset,out,three):
    out.mkdir(parents=True,exist_ok=False)
    d=read(endpoint);tracked=read(tracked)['points'];source=d['sourceFrames'];cams={r['sourceFrame']:r['cameraOffset'] for r in tracked}
    if source!=[r['sourceFrame'] for r in tracked] or d['first']!=[r['xy'] for r in tracked[0]['points']]:raise ValueError('mismatching frame or anchor identities')
    labels=[p['part'] for p in tracked[0]['points']];names=[p+str(i).zfill(2) for i,p in enumerate(labels)];bins={(r['frame'],r['anchor']):r['xy'] for r in d['interior']}
    robot=RobotRaster(asset,384,318);times={f:int(round(robot.seq['Dance'][0][f]*1e6)) for f in source}
    frames=[dict(timeUs=times[f],cameraOffset=cams[f],points=d['first'] if f==source[0] else d['last'] if f==source[-1] else [bins[f,j] for j in range(len(names))]) for f in source]
    obs=dict(ids=names,groups=labels,frames=frames);raw=rebuild(obs)
    hidden=[raw['frames'][source.index(f)] for f in range(13,18)];assert sum(p is not None for r in hidden for p in r['xy'])==0
    before=next(r for r in raw['frames'] if r['timeUs']==times[12]);after=next(r for r in raw['frames'] if r['timeUs']==times[18]);j=next(i for i in range(len(names)) if before['xy'][i] is not None and after['xy'][i] is not None)
    cuts=[dict(id=names[j],fromUs=times[12],toUs=times[18])];art=design_fill(raw,cuts)
    assert raw['frames'][0]=={k:v for k,v in art['frames'][0].items() if k!='generatedIds'} and raw['frames'][-1]=={k:v for k,v in art['frames'][-1].items() if k!='generatedIds'}
    for i,r in enumerate(art['frames']):
        ids=[k for k,(x,y) in enumerate(zip(raw['frames'][i]['xy'],r['xy'])) if x!=y]
        assert ids==([j] if 13<=source[i]<=17 else [])
    (out/'input.json').write_text(json.dumps(obs,separators=(',',':'))+'\n');(out/'design-span.json').write_text(json.dumps(cuts)+'\n')
    stats={}
    for key,v in [('observed',raw),('authored',art)]:
        dest=out/key;save(dest,v);stats[key]=json.loads(subprocess.check_output(['node','tools/check-observation-guide.mjs',str(three),str(dest)]))
    sheet=Image.new('RGB',(4*224,2*210),'#142028');dr=ImageDraw.Draw(sheet);sel=[12,14,17,18]
    for column,f in enumerate(sel):
        i=source.index(f);dx=int(round(9*np.sin((f-2)*.15)));dy=int(round(3*np.sin((f-2)*.16)));im,mask=robot.frame('Dance',f,camera=[43,189+dx,267+dy]);im[mask<0]=(47,57,70)
        if 13<=f<=17:im[:,82:303]=(18,26,34)
        for row,v in enumerate([raw,art]):
            pic=Image.fromarray(im);draw=ImageDraw.Draw(pic);rr=v['frames'][i]
            for k,xy in enumerate(rr['xy']):
                if xy is None:continue
                x,y=np.array(xy)+cams[f];color='#ffb23b' if names[k] in rr.get('generatedIds',[]) else '#55f4da'
                draw.ellipse((x-4,y-4,x+4,y+4),outline=color,width=2)
            sheet.paste(pic.resize((224,185)),(column*224,row*210+20));dr.text((column*224+5,row*210+3),('OBSERVED' if not row else 'AUTHORED')+' | source '+str(f),fill='white')
    sheet.save(out/'compare.webp',lossless=True)
    score=dict(source='RobotExpressive Dance, source-derived 2D endpoint locks, no new depth measurements',sourceFrames=source,manualInputPins=len(names),observedHeadsOnHidden=0,hiddenSlots=len(hidden)*len(names),explicitlyGenerated=5,authoredPoint=names[j],allOtherSamplesUnchanged=True,independentThreeReadback=stats)
    (out/'result.json').write_text(json.dumps(score,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('endpoint','tracked','asset','out','three'):p.add_argument(k,type=Path)
    a=p.parse_args();run(a.endpoint,a.tracked,a.asset,a.out,a.three)
