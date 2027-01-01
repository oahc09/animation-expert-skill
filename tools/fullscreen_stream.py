"""Original transparent 60-frame clip, checkpoint/delta decoder and real EGL restoration.
Physical refresh, compositing and hardware energy are deliberately outside this host test.
"""
import argparse
import hashlib
import io
import json
import math
import os
import random
import resource
import time
from contextlib import contextmanager
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np

SIZE=(1264,2800)
FULL=SIZE[0]*SIZE[1]*4

def base():
    im=Image.new('RGBA',SIZE,(0,0,0,0));d=ImageDraw.Draw(im)
    # Owned celestial mobile; leave corners truly transparent.
    rng=random.Random(351);cx,cy=632,1360
    for _ in range(180):
        dx,dy=rng.gauss(0,240),rng.gauss(0,470);r=rng.choice([1,2,3,5]);x=cx+dx;y=cy+dy
        if 26<x<SIZE[0]-26 and 180<y<SIZE[1]-180:d.ellipse((x-r,y-r,x+r,y+r),fill=(149,208,211,rng.choice([70,120,190,240])))
    for r,w,c in [(492,3,(127,190,196,135)),(426,2,(116,179,192,93)),(355,3,(183,215,191,145))]:
        d.ellipse((cx-r,cy-r*.48,cx+r,cy+r*.48),outline=c,width=w)
    for k in range(36):
        a=math.tau*k/36;x=cx+492*math.cos(a);y=cy+236*math.sin(a)
        d.ellipse((x-3,y-3,x+3,y+3),fill='#afded2')
    for r in range(216,0,-1):
        u=(216-r)/216;rr=int(95+145*u);gg=int(119+90*u);bb=int(167-50*u)
        d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(rr,gg,bb,255))
    d.arc((cx-275,cy-97,cx+275,cy+97),5,170,fill='#f1d5a6',width=13)
    d.arc((cx-282,cy-107,cx+282,cy+107),7,161,fill='#79c8c6',width=3)
    for x,y,r in [(556,1281,14),(583,1278,6),(701,1450,17),(717,1432,6)]:d.ellipse((x-r,y-r,x+r,y+r),outline=(224,210,188,170),width=2)
    return im

def satellite():
    k=3;im=Image.new('RGBA',(132*k,132*k));d=ImageDraw.Draw(im);cx=cy=66*k
    for radius,alpha in [(60,30),(54,55),(45,110)]:
        d.ellipse((cx-radius*k,cy-radius*k,cx+radius*k,cy+radius*k),fill=(113,220,197,alpha))
    d.polygon([(cx,8*k),(79*k,48*k),(122*k,65*k),(79*k,78*k),(66*k,123*k),(53*k,79*k),(9*k,66*k),(53*k,51*k)],fill='#d1f2ac')
    d.ellipse((51*k,51*k,81*k,81*k),fill='#f6f2bf');return im.resize((132,132),Image.Resampling.LANCZOS)
def loc(i):
    a=math.tau*i/60;return (round(632+492*math.cos(a)-66),round(1360+236*math.sin(a)-66))
def source(i,b,s):
    im=b.copy();im.alpha_composite(s,loc(i));return im
def png(im):
    b=io.BytesIO();im.save(b,format='PNG',compress_level=2);return b.getvalue()
def get(z):
    with Image.open(io.BytesIO(z)) as im:return im.convert('RGBA')
def sha(im):return hashlib.sha256(im.tobytes()).hexdigest()
class DeltaStream:
    def __init__(self,b,s):
        self.frames=[];self.golden=[]
        for i in range(60):
            im=source(i,b,s);self.golden.append(sha(im))
            if i%10==0:self.frames.append(((0,0,*SIZE),png(im)));continue
            a=loc(i);p=loc(i-1);box=(min(a[0],p[0]),min(a[1],p[1]),max(a[0],p[0])+132,max(a[1],p[1])+132)
            self.frames.append((box,png(im.crop(box))))
    def seek(self,i):
        i%=60;anchor=i//10*10;im=get(self.frames[anchor][1])
        for j in range(anchor+1,i+1):
            box,blob=self.frames[j];im.paste(get(blob),box[:2]) # replace RGBA, including zero alpha
        return im
def panel(frames):
    checker=Image.new('RGB',(3*220,370),'#13293b');d=ImageDraw.Draw(checker)
    for x in range(0,660,12):
        for y in range(0,370,12):
            if (x//12+y//12)%2==0:d.rectangle((x,y,x+11,y+11),fill='#1e3545')
    for j,im in enumerate(frames):
        im=im.resize((167,370),Image.Resampling.LANCZOS);checker.paste(im,(j*220+26,0),im)
    return checker
class Owner:
    def __init__(self):self.generation=0;self.scene=0;self.visible=False;self.stale=0;self.actions=[]
    def ticket(self):return (self.generation,self.scene)
    def complete(self,ticket,success):
        if ticket!=self.ticket() or not self.visible:self.stale+=1;return False
        self.actions.append('replace' if success else 'retain-last-valid');return success

def exercise_gl(stream):
    from tools.gles_skin_probe import context
    from OpenGL import GL as g
    owner=Owner();metrics=[];peak=0;visibility=0;errors=[];passes=[];full_uploads=0;sub_uploads=0
    for gen in range(21): # establish one live surface, then actually rebuild it twenty times
        with contextmanager(context)():
            renderer=g.glGetString(g.GL_RENDERER).decode()
            tex=int(g.glGenTextures(1));fb=int(g.glGenFramebuffers(1))
            g.glBindTexture(g.GL_TEXTURE_2D,tex);g.glTexParameteri(g.GL_TEXTURE_2D,g.GL_TEXTURE_MIN_FILTER,g.GL_NEAREST)
            g.glTexParameteri(g.GL_TEXTURE_2D,g.GL_TEXTURE_MAG_FILTER,g.GL_NEAREST)
            g.glBindFramebuffer(g.GL_FRAMEBUFFER,fb)
            try:
                owner.generation=gen+1;owner.visible=True;first=(gen*7)%60;im=stream.seek(first)
                g.glTexImage2D(g.GL_TEXTURE_2D,0,g.GL_RGBA8,*SIZE,0,g.GL_RGBA,g.GL_UNSIGNED_BYTE,im.tobytes());full_uploads+=FULL
                g.glFramebufferTexture2D(g.GL_FRAMEBUFFER,g.GL_COLOR_ATTACHMENT0,g.GL_TEXTURE_2D,tex,0)
                if g.glCheckFramebufferStatus(g.GL_FRAMEBUFFER)!=g.GL_FRAMEBUFFER_COMPLETE:raise AssertionError('framebuffer')
                # All RGBA8 bytes, including transparent and semitransparent texels, survive restoration.
                def check(i):
                    raw=g.glReadPixels(0,0,*SIZE,g.GL_RGBA,g.GL_UNSIGNED_BYTE)
                    h=hashlib.sha256(raw).hexdigest()
                    if h!=stream.golden[i]:raise AssertionError(('EGL RGBA8',gen,i))
                check(first);passes.append(first)
                if gen<20:
                    for k in range(5):
                        ticket=owner.ticket();owner.visible=False;visibility+=1
                        assert not owner.complete(ticket,True)
                        owner.scene+=1;owner.visible=True
                        assert not owner.complete(ticket,True)
                        assert not owner.complete(owner.ticket(),False)
                        check(first) # delay or failure cannot replace the last valid resource
                        assert owner.complete(owner.ticket(),True)
                        i=(first+1)%60
                        box,blob=stream.frames[i];p=get(blob)
                        g.glTexSubImage2D(g.GL_TEXTURE_2D,0,box[0],box[1],p.width,p.height,g.GL_RGBA,g.GL_UNSIGNED_BYTE,p.tobytes())
                        sub_uploads+=p.width*p.height*4;check(i);first=i
                peak=max(peak,1);errors.append(int(g.glGetError()));g.glFinish()
            finally:
                g.glDeleteFramebuffers(1,[fb]);g.glDeleteTextures([tex])
                if g.glIsTexture(tex) or g.glIsFramebuffer(fb):raise AssertionError('handle not destroyed')
    if any(errors) or visibility!=100 or owner.stale!=200:raise AssertionError('lifecycle counters')
    return dict(renderer=renderer,physicalDevice=False,realContextRecreations=20,initialPlusRestoredReadbacks=passes,
                appVisibilityCycles=visibility,sceneSwaps=owner.scene,staleOrHiddenCompletionsRejected=owner.stale,
                forcedLoadFailures=owner.actions.count('retain-last-valid'),successfulReplacements=owner.actions.count('replace'),
                fullUploadBytes=full_uploads,updateUploadBytes=sub_uploads,texturePayloadPeakBytes=FULL*peak,
                leakedOwnedTexturesOrFBOs=0,glErrors=errors)

def run(out):
    out.mkdir(parents=True,exist_ok=True);b,s=base(),satellite();stream=DeltaStream(b,s)
    order=list(range(60));shuffle=order.copy();random.Random(174).shuffle(shuffle)
    seq=[];times=[]
    for label,indices in [('forward',order),('reverse',order[::-1]),('shuffled',shuffle),('loop',[-1,0,59,60,61])]:
        for i in indices:
            start=time.perf_counter_ns();im=stream.seek(i);t=time.perf_counter_ns()-start
            if sha(im)!=stream.golden[i%60]:raise AssertionError((label,i))
            if label=='shuffled':times.append(t/1e6)
        seq.append(dict(order=label,checked=len(indices)))
    assert source(60,b,s).tobytes()==source(0,b,s).tobytes()
    middle=stream.seek(15);alpha=np.asarray(middle.getchannel('A'));n=int(np.sum((alpha>0)&(alpha<255)));assert n>256
    panel([stream.seek(i) for i in [0,15,36]]).save(out/'poses.png')
    report=dict(size=SIZE,frames=60,fps=30,asset='original astral mobile, straight RGBA8',cpuChecks=seq,
        keyInterval=10,encodedBytes=sum(len(z) for _,z in stream.frames),uncompressedClipBytes=60*FULL,
        randomSeekHostP95ms=float(np.percentile(times,95)),randomSeekHostSamplesMs=times,
        semiTransparentPixels=n,gpu=exercise_gl(stream),peakProcessRSSKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        limits='Cold decode from in-memory PNG records. Host RSS includes all allocators. No Android OS callbacks, thermal, display-present or power claims.')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    os.environ.setdefault('EGL_PLATFORM','surfaceless');os.environ.setdefault('PYOPENGL_PLATFORM','egl')
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);run(p.parse_args().out)
