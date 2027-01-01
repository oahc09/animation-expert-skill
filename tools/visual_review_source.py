"""Produce UNBLINDED source clips from an actual, unmodified B replay; an independent curator masks them later."""
import argparse,json,hashlib
from pathlib import Path
from tools.polish import motion,paint,landscape

def emit(trace,out):
    d=json.loads(trace.read_bytes());rows=d['frames'];m=d['meta']
    if m.get('case')!='B' or m.get('disabled')!='none' or len(rows)!=211 or any(abs(int(f['atUs'])-i*1e6/30)>1 for i,f in enumerate(rows)):
        raise ValueError('fresh ordinary 211-frame 30fps B replay required')
    t,=[i for i,f in enumerate(rows) if 'touch' in f['events']];ids=range(t-6,t+45)
    out.mkdir(parents=True,exist_ok=False);bg=landscape('B',int(m['seedId']))
    rec=dict(case='B-touch',fps=30);by={}
    for label,strength in [('baseline',0.),('candidate',1.)]:
        dst=out/label;dst.mkdir();poses=list(motion(rows,strength));paths=[];hashes=[]
        for i in ids:
            p=dst/f'{i:04}.png';im=paint(bg,rows[i],poses[i]);im.save(p);paths.append(str(p.resolve()));hashes.append(hashlib.sha256(im.convert('RGBA').tobytes()).hexdigest())
        rec[label+'Frames']=paths;by[label]=hashes
    changed=[i for i,a,b in zip(ids,by['baseline'],by['candidate']) if a!=b]
    if not changed or len(changed)==len(ids):raise ValueError('missing change or unchanged control')
    public=dict(scope='unblinded stimulus inventory, no rating, no acceptance',scene='B',sourceTraceSHA256=hashlib.sha256(trace.read_bytes()).hexdigest(),sourceSeed=m['seedId'],framesPerSide=len(ids),fromFrame=ids[0],lastFrame=ids[-1],fps=30,viewport=[768,960],changedFrameNumbers=changed,rawRgbaSHA256=by)
    (out/'source.json').write_text(json.dumps(dict(pairs=[rec],rateBy=[],implementers=[]),indent=2)+'\n')
    (out/'inventory.json').write_text(json.dumps(public,indent=2)+'\n')
    return public
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--trace',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();r=emit(a.trace,a.out);print(r['framesPerSide'],len(r['changedFrameNumbers']),'unblinded frames; zero ratings')
