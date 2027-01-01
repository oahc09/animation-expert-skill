"""Opt-in RGB observer: initial keypoint neighbourhoods vote for a local similarity; no truth or clip names."""
import cv2,numpy as np
from tools.visible_tracks import VisibleTracks,gray,zscore
class FeatureRebind(VisibleTracks):
    def __init__(self,frame,seeds):
        super().__init__(frame,seeds);self.first=self.g.copy()
        self.sift=cv2.SIFT_create(nfeatures=1200,contrastThreshold=.014,edgeThreshold=12)
        self.ref,self.desc=self.sift.detectAndCompute(self.first,None)
        self.xy=np.array([k.pt for k in self.ref],np.float32);self.bf=cv2.BFMatcher()
        u,v=np.meshgrid(np.arange(-6,7),np.arange(-6,7));self.grid=np.stack([u,v],axis=-1).astype('float32')
    def update(self,frame):
        prev=self.pos.copy();oldlive=self.live.copy();rows=super().update(frame);g=self.g
        kp,desc=self.sift.detectAndCompute(g,None)
        if desc is None or len(kp)<2 or self.desc is None or len(self.ref)<2:
            pairs=[]
        else:
            F=self.bf.knnMatch(self.desc,desc,k=2);B=self.bf.knnMatch(desc,self.desc,k=2)
            pairs=[(m.queryIdx,m.trainIdx) for m,n in F if m.distance<.82*n.distance and B[m.trainIdx][0].trainIdx==m.queryIdx and B[m.trainIdx][0].distance<.82*B[m.trainIdx][1].distance]
        if pairs:
            ids,js=np.array(pairs).T;src=self.xy[ids];dst=np.array([kp[j].pt for j in js],np.float32)
        else:src=dst=np.empty((0,2))
        for i,seed in enumerate(self.seed):
            use=np.flatnonzero(np.linalg.norm(src-seed,axis=1)<32)
            opts=[]
            for pos in use:
                sr=self.ref[ids[pos]];dr=kp[js[pos]];s=dr.size/sr.size;th=np.deg2rad(dr.angle-sr.angle)
                if not .52<s<1.9:continue
                A=s*np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]])
                pr=dst[pos]+(src[use]-src[pos])@A.T;inl=use[np.linalg.norm(pr-dst[use],axis=1)<2.8]
                # OpenCV SIFT emits multi-angle duplicates; do not count one pixel region as three landmarks.
                if len({tuple((src[j]/3).round()) for j in inl})<3 or np.linalg.norm(np.ptp(src[inl],axis=0))<10:continue
                X=src[inl].astype(float);Y=dst[inl].astype(float);xx=X-X.mean(0);yy=Y-Y.mean(0);den=(xx*xx).sum()
                a=(xx*yy).sum()/den;b=(xx[:,0]*yy[:,1]-xx[:,1]*yy[:,0]).sum()/den
                M=np.array([[a,-b],[b,a]]);p=(seed-X.mean(0))@M.T+Y.mean(0)
                uv=(self.grid@M.T+p).astype('float32');win=cv2.remap(frame,uv,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
                sc=zscore(self.tpl[i],gray(win));col=self.chroma[i].astype(float);obs=win.astype(float)
                delta=np.linalg.norm(col/np.maximum(col.sum(2,keepdims=True),1)-obs/np.maximum(obs.sum(2,keepdims=True),1),axis=2)
                if sc>.76 and np.median(delta)<.135:opts.append((sc,p))
            opts.sort(key=lambda x:-x[0]);proposal=None
            if opts and not any(np.linalg.norm(p-opts[0][1])>4 and score>opts[0][0]-.08 for score,p in opts[1:]):proposal=opts[0]
            row=rows[i]
            if proposal is not None and (row['xy'] is None or np.linalg.norm(proposal[1]-row['xy'])<3 or proposal[0]>.89):
                score,p=proposal;self.live[i]=True;self.pos[i]=p;rows[i]=dict(xy=p.tolist(),source='observed' if oldlive[i] else 'reacquired',confidence=score)
            elif row['xy'] is not None:
                # A matching local patch alone cannot identify the point after genuine occlusion.
                d=np.array(row['xy'],dtype='float32').reshape(1,1,2);s=seed.reshape(1,1,2)
                k=dict(winSize=(25,25),maxLevel=2,criteria=(3,30,.01),flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
                c,ok,_=cv2.calcOpticalFlowPyrLK(self.first,g,s,d.copy(),**k);back,ok2,_=cv2.calcOpticalFlowPyrLK(g,self.first,d,s.copy(),**k)
                if not(ok[0,0] and ok2[0,0] and np.linalg.norm(c-d)<2.5 and np.linalg.norm(back-s)<2.5):
                    self.live[i]=False;self.pos[i]=prev[i];rows[i]=dict(xy=None,source='unknown',confidence=0.)
        return rows

class ConfirmedTracks:
 """Export only positions corroborated within two pixels. Unknown is not recovery."""
 def __init__(self,frame,seeds):self.a=VisibleTracks(frame,seeds);self.b=FeatureRebind(frame,seeds);self.live=np.ones(len(seeds),bool)
 def update(self,frame):
  a=self.a.update(frame);b=self.b.update(frame);out=[]
  for i,(u,v) in enumerate(zip(a,b)):
   if u['xy'] is not None and v['xy'] is not None and np.linalg.norm(np.array(u['xy'])-v['xy'])<=2:
    out.append(dict(xy=v['xy'],source='observed' if self.live[i] else 'reacquired',confidence=min(u['confidence'],v['confidence'])));self.live[i]=True
   else:out.append(dict(xy=None,source='unknown',confidence=0.));self.live[i]=False
  return out
