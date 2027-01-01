"""RGB-only foreground reacquisition. Independent past appearances vote; disagreement or symmetry stays unknown."""
import cv2,numpy as np
from tools.confirmed_tracks import ConfirmedTracks
from tools.visible_tracks import patch,gray,chroma_consistent
class PatchBank:
    def __init__(self,frame,seeds):
        self.base=ConfirmedTracks(frame,seeds);self.ref=np.asarray(seeds,np.float32);self.live=np.ones(len(seeds),bool);self.last=self.ref.copy()
        self.bank=[[(0,patch(frame,p,8))] for p in self.ref];self.t=0;self.pending=[None]*len(seeds)
    def update(self,frame):
        self.t+=1;prev=self.live.copy();out=self.base.update(frame);g=gray(frame)
        for i,o in enumerate(out):
            if o['xy'] is not None:
                v=np.array(o['xy'],np.float32);self.last[i]=v;self.live[i]=True;self.pending[i]=None
                # No guesses enter memory. Two fresh independently confirmed measurements and a time gap
                # are required; retain the initial appearance when evicting an old view.
                if prev[i] and o['source']=='observed' and o['confidence']>.78 and self.t-self.bank[i][-1][0]>=2:
                    t=patch(frame,v,8)
                    if t is not None and gray(t).std()>=8:
                        self.bank[i].append((self.t,t));self.bank[i]=self.bank[i][:1]+self.bank[i][1:][-4:]
                continue
            self.live[i]=False
            if len(self.bank[i])<2:continue
            sx,sy=np.rint(self.last[i]).astype(int);rad=78
            x0=max(0,sx-rad);x1=min(g.shape[1],sx+rad+1);y0=max(0,sy-rad);y1=min(g.shape[0],sy+rad+1)
            roi=g[y0:y1,x0:x1];votes=[]
            if min(roi.shape)<17:continue
            for at,t in self.bank[i]:
                if t is None:continue
                a=gray(t);scores=cv2.matchTemplate(roi,a,cv2.TM_CCOEFF_NORMED)
                _,strength,_,(x,y)=cv2.minMaxLoc(scores)
                if strength<.84:continue
                others=scores.copy();others[max(0,y-5):y+6,max(0,x-5):x+6]=-1
                v=np.array([x0+x+8,y0+y+8],np.float32)
                if strength-float(others.max())<.065 or not chroma_consistent(t[2:-2,2:-2],frame,v):continue
                votes.append((strength,v,at))
            best=None
            for strength,v,at in votes:
                close=[(s,q,k) for s,q,k in votes if np.linalg.norm(q-v)<=2.25]
                if len(close)<2:continue
                far=[s for s,q,_ in votes if np.linalg.norm(q-v)>4.5]
                if far and max(far)>=min(s for s,_,_ in close)-.04:continue
                if best is None or len(close)>best[0]:
                    best=len(close),np.median([q for _,q,_ in close],axis=0),min(s for s,_,_ in close)
            if best is None:self.pending[i]=None;continue
            _,v,conf=best
            # Require support in two different query frames; solitary new views are merely candidates.
            last=self.pending[i];self.pending[i]=v.copy()
            if last is None or np.linalg.norm(v-last)>9:continue
            self.last[i]=v;self.live[i]=True
            out[i]=dict(xy=v.tolist(),source='observed' if prev[i] else 'reacquired',confidence=float(conf))
        return out
