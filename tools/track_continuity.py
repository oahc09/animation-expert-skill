"""Conservative rolling appearance on contiguous observed frames, not a new identity oracle.
A changing appearance can be followed only while an independently moving local
neighbourhood supports the point. After a gap, the original anchor and global
ambiguity check still govern re-entry. No future data or other user query used.
"""
import cv2
import numpy as np
from tools.track_identity import SceneIdentityTracks
from tools.visible_tracks import gray, patch, zscore, chroma_consistent

# Offsets within the original 13-pixel patch. They are local support,
# not separate labelled trajectories or points on an assumed known object.
SUPPORT = np.array([[0,0],[-4,0],[4,0],[0,-4],[0,4],[-4,-4],[-4,4],[4,-4],[4,4]],'float32')
FLOW = dict(winSize=(19,19),maxLevel=2,
            criteria=(cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,24,.01))


class RollingPoint(SceneIdentityTracks):
    def __init__(self,frame,seed):
        super().__init__(frame,[seed])
        self.last_rgb=frame.copy()

    def continuous(self,frame,g):
        # First anchor and subsequent gap re-entry remain immutable.
        p=self.pos[0]
        before=patch(self.g,p,6)
        color=patch(self.last_rgb,p,6)
        if before is None or before.std()<4 or color is None:
            return None
        start=(p+SUPPORT).reshape(-1,1,2)
        q,ok,err=cv2.calcOpticalFlowPyrLK(self.g,g,start,None,**FLOW)
        if q is None:
            return None
        back,okb,_=cv2.calcOpticalFlowPyrLK(g,self.g,q,None,**FLOW)
        if back is None:
            return None
        good=ok[:,0].astype(bool)&okb[:,0].astype(bool)&(err[:,0]<28)&(np.linalg.norm(back-start,axis=2)[:,0]<1.15)
        if not good[0] or np.count_nonzero(good)<5:
            return None
        # A robust affine fit over nearby observations guards against crossing
        # a discontinuity or unrelated moving object. A full rank support
        # set is required; it does not authorize continued tracking on a gap.
        mask=good.copy();mask[0]=False
        if np.linalg.matrix_rank(np.c_[SUPPORT[mask],np.ones(mask.sum())])<3:
            return None
        M,inliers=cv2.estimateAffinePartial2D(start[mask,0],q[mask,0],method=cv2.RANSAC,
                                            ransacReprojThreshold=1.15,maxIters=128,refineIters=5)
        if M is None or inliers.sum()<4:
            return None
        predicted=M[:,:2]@p+M[:,2]
        v=q[0,0]
        if np.linalg.norm(predicted-v)>1.15:
            return None
        score=zscore(before,patch(g,v,6))
        if score<=.52 or not chroma_consistent(color,frame,v):
            return None
        return v,float(score)

    def update(self,frame):
        g=gray(frame)
        result=self.continuous(frame,g) if self.live[0] and not self.unresolved[0] else None
        if result is None:
            # Force the existing original-anchor reacquisition path. Do not
            # turn a stale rolling patch into permission to re-identify.
            self.live[0]=False
            row=super().update(frame)[0]
        else:
            v,score=result
            self.pos[0]=v;self.g=g;self.live[0]=True
            row=dict(xy=v.astype(float).tolist(),confidence=float(max(0,min(1,score))),
                     source='observed',verification='rolling-neighbourhood')
        self.last_rgb=frame.copy()
        return [row]


class ContinuousTracks:
    """ independent observation sets; per-query results don't depend on additional query points. """
    def __init__(self,frame,seeds):
        self.points=[RollingPoint(frame,seed) for seed in seeds]

    def update(self,frame):
        return [p.update(frame)[0] for p in self.points]


if __name__=='__main__':
    import argparse
    from pathlib import Path
    from tools.track_identity import run
    p=argparse.ArgumentParser()
    p.add_argument('manifest',type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();run(a.manifest,a.out,observer_type=ContinuousTracks)
