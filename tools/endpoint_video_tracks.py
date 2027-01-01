"""Editable two-key RGB track. Follow each chosen endpoint only while adjacent-frame evidence is unbroken."""
import argparse,json
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from tools.visible_tracks import gray,patch,zscore,chroma_consistent

def one_way(frames,pins):
    n=len(pins);pos=np.full((n,2),-1.,'float32');live=np.zeros(n,bool);anchor=[];color=[]
    for i,p in enumerate(pins):
        if p is not None:
            a=np.asarray(p,dtype='float32')
            if a.shape!=(2,) or not np.isfinite(a).all():raise ValueError('pins must be finite pixel x,y or null')
            pos[i]=a
        img=patch(frames[0],pos[i],6);color.append(img);v=None if img is None else gray(img);anchor.append(v)
        live[i]=v is not None and v.std()>=7
    def snapshot():return [p.astype(float).tolist() if ok else None for p,ok in zip(pos,live)]
    rows=[snapshot()];last=gray(frames[0])
    for frame in frames[1:]:
        ids=np.flatnonzero(live);g=gray(frame)
        if len(ids):
            src=pos[ids].reshape(-1,1,2)
            kw=dict(winSize=(19,19),maxLevel=2,criteria=(3,30,.01))
            q,ok,e=cv2.calcOpticalFlowPyrLK(last,g,src,None,**kw)
            back,ok2,_=cv2.calcOpticalFlowPyrLK(g,last,q,None,**kw)
            for j,i in enumerate(ids):
                x=q[j,0];v=patch(g,x,6);prev=patch(last,src[j,0],6)
                good=bool(ok[j,0] and ok2[j,0] and np.linalg.norm(back[j,0]-src[j,0])<.85 and e[j,0]<22 and v is not None and v.std()>=6 and zscore(prev,v)>.78 and zscore(anchor[i],v)>.60 and chroma_consistent(color[i],frame,x))
                if good:pos[i]=x
                else:live[i]=False
        rows.append(snapshot());last=g
    return rows

def confirm_chain(frames,rows):
    """Do not let a later template reacquisition reconnect an endpoint's broken flow path."""
    from tools.confirmed_tracks import ConfirmedTracks
    ids=[i for i,p in enumerate(rows[0]) if p is not None]
    if not ids:return rows
    checked=ConfirmedTracks(frames[0],[rows[0][i] for i in ids])
    confirmed=[list(row) for row in rows]
    for t,frame in enumerate(frames[1:],1):
        rgb=checked.update(frame)
        for i,obs in zip(ids,rgb):
            q=rows[t][i];v=obs['xy']
            if q is None or v is None or np.linalg.norm(np.asarray(q)-v)>2:confirmed[t][i]=None
    return confirmed

def link(frames,first,last,profile='flow'):
    if len(frames)<2 or not first or len(last)!=len(first):raise ValueError('two frames and equally sized start/end pins required')
    if any(f.dtype!=np.uint8 or f.ndim!=3 or f.shape[2]!=3 or f.shape!=frames[0].shape for f in frames):raise ValueError('RGB8 frames in one fixed viewport are required')
    if profile not in ('flow','consensus'):raise ValueError('unknown endpoint observation profile')
    h,w=frames[0].shape[:2]
    for p in (*first,*last):
        if p is None:continue
        a=np.asarray(p,dtype='float64')
        if a.shape!=(2,) or not np.isfinite(a).all() or not (0<=a[0]<w and 0<=a[1]<h):
            raise ValueError('endpoint pin outside the fixed viewport or not finite x,y')
    f=one_way(frames,first);rev=frames[::-1];b=one_way(rev,last)
    if profile=='consensus':f=confirm_chain(frames,f);b=confirm_chain(rev,b)
    b=b[::-1];out=[]
    for i,(aa,bb) in enumerate(zip(f,b)):
        row=[]
        for j,(a,z) in enumerate(zip(aa,bb)):
            if i==0 or i==len(frames)-1:
                locked=first[j] if i==0 else last[j]
                row.append(dict(xy=None if locked is None else list(map(float,locked)),source='missing-key' if locked is None else 'locked-input'));continue
            if a is not None and z is not None:
                if np.linalg.norm(np.array(a)-z)>2:row.append(dict(xy=None,source='disagreement'));continue
                row.append(dict(xy=((np.array(a)+z)*.5).tolist(),source='two-sided'))
            elif a is not None:row.append(dict(xy=a,source='start-observed'))
            elif z is not None:row.append(dict(xy=z,source='end-observed'))
            else:row.append(dict(xy=None,source='unknown'))
        out.append(row)
    return out

def run(manifest,out):
    d=json.loads(manifest.read_bytes());entries=d['frames'];times=[e['timeUs'] for e in entries]
    if not all(type(t)==int for t in times) or any(b<=a for a,b in zip(times,times[1:])):raise ValueError('strictly increasing integer source timestamps required')
    frames=[]
    for r in entries:
        with Image.open(manifest.parent/r['file']) as img:frames.append(np.array(img.convert('RGB')))
    q=link(frames,d['first'],d['last'],d.get('profile','flow'));result=dict(scope='offline source and end anchor assisted; not unassisted video reconstruction',frames=[dict(timeUs=t,points=points) for t,points in zip(times,q)])
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('x') as f:json.dump(result,f,allow_nan=False)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.manifest,a.out)
