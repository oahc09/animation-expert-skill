"""Sparse observer that refuses an identity after unobserved motion when another compatible image region exists.
No geometry, source part IDs or future data. Distinguish unidentifiable objects from merely low flow confidence.
"""
import cv2,numpy as np
from tools.visible_tracks import VisibleTracks,gray,chroma_consistent

class SceneIdentityTracks(VisibleTracks):
    def __init__(self,frame,seeds):
        super().__init__(frame,seeds)
        self.ambiguous=np.array([self.duplicate(frame,self.g,p,i,1.) for i,p in enumerate(seeds)],bool)
        self.unresolved=np.zeros(len(seeds),bool)
    def duplicate(self,frame,g,xy,i,score):
        tpl=self.tpl[i];corr=cv2.matchTemplate(g,tpl,cv2.TM_CCOEFF_NORMED);h,w=tpl.shape
        x=int(round(xy[0]-(w-1)/2));y=int(round(xy[1]-(h-1)/2))
        # Peaks clustered within one support are the same putative patch, not another object.
        def suppress(u,v):
            corr[max(v-h+1,0):v+h,max(u-w+1,0):u+w]=-1
        suppress(x,y);threshold=max(.87,score-.085) # existing reacquisition criteria, no motion-/asset-conditioned tuning
        while True:
            _,val,_,(u,v)=cv2.minMaxLoc(corr)
            if val<threshold:return False
            if chroma_consistent(self.chroma[i],frame,(u+(w-1)/2,v+(h-1)/2)):return True
            suppress(u,v)
    def update(self,frame):
        live=self.live.copy();rows=super().update(frame)
        for i,row in enumerate(rows):
            if not live[i] and row['xy'] is not None and not self.unresolved[i]:
                if self.ambiguous[i] or self.duplicate(frame,self.g,row['xy'],i,row['confidence']):self.unresolved[i]=True
            if self.unresolved[i]:
                self.live[i]=False;rows[i]={'xy':None,'source':'unknown','confidence':0.,'reason':'post-gap identity ambiguous; a new explicit anchor is required'}
        return rows

def run(manifest,out,observer_type=SceneIdentityTracks):
    import json
    from pathlib import Path
    from PIL import Image
    data=json.loads(manifest.read_bytes());frames=data['frames'];seeds=data['first']
    if not frames or not seeds:raise ValueError('frames and initial 2D pins required')
    last=None;observer=None;rows=[];shape=None;root=manifest.resolve().parent
    for entry in frames:
        at=entry['timeUs'];p=(root/entry['file']).resolve()
        if not p.is_relative_to(root) or type(at)!=int or at<0 or (last is not None and at<=last):raise ValueError('relative local frame and increasing integer microseconds required')
        with Image.open(p) as im:rgb=np.array(im.convert('RGB'))
        if observer is None:
            a=np.asarray(seeds,dtype=float)
            if a.ndim!=2 or a.shape[1]!=2 or not np.isfinite(a).all():raise ValueError('finite x,y coordinates required')
            observer=observer_type(rgb,seeds);shape=rgb.shape;points=[{'xy':list(map(float,v)),'source':'explicit-seed','confidence':1.} for v in seeds]
        else:
            if rgb.shape!=shape:raise ValueError('frames must share the original viewport')
            points=observer.update(rgb)
        rows.append({'timeUs':at,'points':points});last=at
    with out.open('x') as f:json.dump({'space':'screen pixels; null is unknown, never a held key','frames':rows},f,allow_nan=False);f.write('\n')
if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();run(a.manifest,a.out)
