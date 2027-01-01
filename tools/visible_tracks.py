"""Sparse RGB tracking; no labels, source geometry or future frames are accepted after seed initialization."""
import cv2
import numpy as np

def gray(im):return cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)
def patch(im,p,rad):
    x,y=p
    if not(rad+1<=x<im.shape[1]-rad-1 and rad+1<=y<im.shape[0]-rad-1):return None
    return cv2.getRectSubPix(im,(2*rad+1,2*rad+1),tuple(map(float,p)))
def zscore(a,b):
    if a is None or b is None:return 0.
    a=a.astype(float);b=b.astype(float);a-=a.mean();b-=b.mean()
    return float((a*b).sum()/max(1e-8,np.linalg.norm(a)*np.linalg.norm(b)))

def chroma_consistent(anchor, frame, xy):
    """Reject an isoluminant replacement even if optical flow and grayscale NCC both agree.
    Per-pixel RGB proportions ignore common exposure gain. Very dark pixels are not
    reliable colour measurements; fall back to the existing intensity tests there.
    """
    now=patch(frame,xy,6)
    if now is None:return False
    a=anchor.astype('float32');b=now.astype('float32')
    sa=a.sum(axis=2);sb=b.sum(axis=2);keep=(sa>45)&(sb>45)
    if keep.sum()<12:return True
    err=np.linalg.norm(a[keep]/sa[keep,None]-b[keep]/sb[keep,None],axis=1)
    return np.median(err)<.19

class VisibleTracks:
    def __init__(self,frame,seeds):
        self.g=gray(frame);self.seed=np.array(seeds,'float32');self.pos=self.seed.copy();self.live=np.ones(len(seeds),bool)
        self.tpl=[patch(self.g,p,6) for p in seeds];self.chroma=[patch(frame,p,6) for p in seeds]
        if any(t is None or t.std()<4 for t in self.tpl):raise ValueError('insufficient distinguishable first-frame texture')
    def update(self,frame):
        g=gray(frame);p=self.pos.reshape(-1,1,2);kw=dict(winSize=(19,19),maxLevel=2,criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,24,.01))
        q,ok,err=cv2.calcOpticalFlowPyrLK(self.g,g,p,None,**kw);b,okb,_=cv2.calcOpticalFlowPyrLK(g,self.g,q,None,**kw)
        fb=np.linalg.norm(b-p,axis=2)[:,0];out=[]
        for i,v in enumerate(q[:,0]):
            score=zscore(self.tpl[i],patch(g,v,6));good=self.live[i] and ok[i,0] and okb[i,0] and fb[i]<1.15 and err[i,0]<28 and score>.52 and chroma_consistent(self.chroma[i],frame,v)
            method='observed'
            if not good:
                method='unknown';cx,cy=np.rint(self.pos[i]).astype(int);rad=42
                x0=max(0,cx-rad);y0=max(0,cy-rad);roi=g[y0:min(g.shape[0],cy+rad+1),x0:min(g.shape[1],cx+rad+1)]
                if min(roi.shape)>=13:
                    scores=cv2.matchTemplate(roi,self.tpl[i],cv2.TM_CCOEFF_NORMED);_,strong,_,(u,w)=cv2.minMaxLoc(scores)
                    dup=scores.copy();dup[max(0,w-6):w+7,max(0,u-6):u+7]=-1
                    if strong>.87 and strong-dup.max()>.085:
                        candidate=np.array([x0+u+6,y0+w+6],dtype='float32')
                        if chroma_consistent(self.chroma[i],frame,candidate):v=candidate;good=True;score=strong;method='reacquired'
            if good:self.pos[i]=v
            self.live[i]=bool(good);out.append(dict(xy=self.pos[i].astype(float).tolist() if good else None,confidence=float(max(0,min(1,score))) if good else 0.,source=method))
        self.g=g;return out

def fit_visible_layer(rest,rows,previous=None):
    """Estimate a camera-free similarity and a weighted ARAP graph residual, never export unseen points."""
    from scipy.spatial import Delaunay,QhullError
    rest=np.asarray(rest,float);n=len(rest);ids=[i for i,r in enumerate(rows) if r.get('cameraStabilized') is not None]
    if len(ids)<3:return dict(status='UNKNOWN',keys=[None]*n)
    target=np.array([rows[i]['cameraStabilized'] for i in ids])
    A,mask=cv2.estimateAffinePartial2D(rest[ids],target,method=cv2.RANSAC,ransacReprojThreshold=3)
    if A is None or mask.sum()<3:return dict(status='UNKNOWN',keys=[None]*n)
    h=np.c_[rest,np.ones(n)];rigid=h@A.T
    try:tri=Delaunay(rest).simplices
    except QhullError:return dict(status='UNKNOWN',keys=[None]*n)
    edges=sorted({tuple(sorted((int(a),int(b)))) for f in tri for a,b in zip(f,np.roll(f,1))});D=np.zeros((len(edges),n))
    for i,(a,b) in enumerate(edges):D[i,a]=1;D[i,b]=-1
    weight=np.zeros(n);obs=np.zeros((n,2));weight[ids]=[max(.05,rows[i]['confidence']) for i in ids];obs[ids]=target
    init=rigid.copy();prior=rigid.copy();priorw=np.zeros(n)
    if previous is not None:
        for i,v in enumerate(previous.get('keys',[])):
            if v is not None:prior[i]=v;priorw[i]=.03
    # Local/global ARAP relative to the rigid prediction: permit rotation, penalize stretch, plus tiny time term on visible history.
    adj=[[] for _ in rest]
    for a,b in edges:adj[a].append(b);adj[b].append(a)
    for _ in range(3):
        R=[]
        for i,ns in enumerate(adj):
            covariance=(init[i]-init[ns]).T@(rigid[i]-rigid[ns]);u,_,vt=np.linalg.svd(covariance)
            u[:,-1]*=np.sign(np.linalg.det(u@vt));R.append(u@vt)
        e=np.array([.5*(R[a]+R[b])@(rigid[a]-rigid[b]) for a,b in edges])
        residual=np.linalg.norm(init-obs,axis=1);robust=weight*np.minimum(1,3/np.maximum(residual,1e-12))
        K=np.diag(robust+priorw)+.12*(D.T@D)
        init=np.linalg.solve(K,robust[:,None]*obs+priorw[:,None]*prior+.12*D.T@e)
    return dict(status='OBSERVED',similarity=A.tolist(),keys=[init[i].tolist() if i in ids else None for i in range(n)],
                rigidObservationMedian=float(np.median(np.linalg.norm(rigid[ids]-target,axis=1))),
                residualObservationMedian=float(np.median(np.linalg.norm(init[ids]-target,axis=1))))
