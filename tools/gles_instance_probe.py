"""Case D reference slice. Actual instanced GLES colour, depth-tested, light-view and velocity draws."""
import argparse
import ctypes
import json
import math
from contextlib import contextmanager
from pathlib import Path
import subprocess
import numpy as np
from PIL import Image,ImageDraw
from tools.gles_skin_probe import ROOT,context
SIZE=256
VERT="""#version 300 es
precision highp float;
layout(location=0) in vec2 local;
layout(location=1) in vec2 center;
layout(location=2) in vec2 prevL;
layout(location=3) in vec2 currL;
layout(location=4) in vec2 prevR;
layout(location=5) in vec2 currR;
layout(location=6) in float depth;
uniform highp int passID; uniform float cell;
out vec2 velocity;flat out float value;
void main(){
 vec2 offset=vec2(0),prev=vec2(0);float part=0.0;
 if(gl_VertexID>=6 && gl_VertexID<9){offset=currL;prev=prevL;part=1.0;}
 if(gl_VertexID>=9){offset=currR;prev=prevR;part=1.0;}
 vec2 thisPoint=center+(local+offset)*cell;
 velocity=(offset-prev)*cell; value=part;
 if(passID==2)thisPoint+=vec2(.12,-.16)*cell*(1.+depth);
 gl_Position=vec4(thisPoint,depth,1.);
}
"""
FRAG="""#version 300 es
precision highp float;in vec2 velocity;flat in float value;uniform highp int passID;out vec4 rgba;
void main(){if(passID==0)rgba=vec4(mix(vec3(.82,.69,.46),vec3(.96,.48,.40),value),1.);
else if(passID==1)rgba=vec4(vec3(gl_FragCoord.z),1.);
else if(passID==2)rgba=vec4(vec3(.17),1.);
else rgba=vec4(clamp(vec2(.5)+velocity*16.,0.,1.),.5,1.);}
"""

def native(n,stagger,bake):
    return json.loads(subprocess.check_output([str(ROOT/'out/cpu/instance_poses'),'cases/lamb.json',str(n),
        'stagger' if stagger else 'sync','bake' if bake else 'live'],cwd=ROOT))

def submit(g,prog,vbo,data,p):
    n=data['count'];grid=math.isqrt(n);cell=.87/grid
    attr=[]
    for i,pair in enumerate(data['samples']):
        old,new=(np.asarray(x).reshape(5,2) for x in pair)
        # GPU consumes the translation of both ear tips from the actual authored rig.
        # A small mobile proxy, not the full wool/cloth render mesh used in B/K.
        px=-1+(2*(i%grid)+1)/grid;py=-1+(2*(i//grid)+1)/grid
        attr.append([px,py,*old[2],*new[2],*old[4],*new[4],-.6+.7*(i+1)/n])
    raw=np.ascontiguousarray(attr,np.float32)
    g.glBindBuffer(g.GL_ARRAY_BUFFER,vbo);g.glBufferData(g.GL_ARRAY_BUFFER,raw.nbytes,raw,g.GL_STREAM_DRAW)
    g.glUniform1i(g.glGetUniformLocation(prog,'passID'),p);g.glUniform1f(g.glGetUniformLocation(prog,'cell'),cell)
    g.glClearColor(0,0,0,0);g.glClear(g.GL_COLOR_BUFFER_BIT|g.GL_DEPTH_BUFFER_BIT);g.glDrawArraysInstanced(g.GL_TRIANGLES,0,12,n)
    return np.frombuffer(g.glReadPixels(0,0,SIZE,SIZE,g.GL_RGBA,g.GL_UNSIGNED_BYTE),np.uint8).reshape(SIZE,SIZE,4).copy()

def run(out):
    from OpenGL import GL as g
    from OpenGL.GL import shaders
    if out.exists():raise FileExistsError('choose fresh output')
    out.mkdir(parents=True);records=[];sheets=[];frames={}
    with contextmanager(context)():
        backend=g.glGetString(g.GL_RENDERER).decode()
        prog=shaders.compileProgram(shaders.compileShader(VERT,g.GL_VERTEX_SHADER),shaders.compileShader(FRAG,g.GL_FRAGMENT_SHADER),validate=False)
        vao=int(g.glGenVertexArrays(1));bufs=list(map(int,g.glGenBuffers(2)));fb=int(g.glGenFramebuffers(1));rbs=list(map(int,g.glGenRenderbuffers(2)))
        try:
            g.glBindFramebuffer(g.GL_FRAMEBUFFER,fb)
            for rb,kind,target in zip(rbs,[g.GL_RGBA8,g.GL_DEPTH_COMPONENT24],[g.GL_COLOR_ATTACHMENT0,g.GL_DEPTH_ATTACHMENT]):
                g.glBindRenderbuffer(g.GL_RENDERBUFFER,rb);g.glRenderbufferStorage(g.GL_RENDERBUFFER,kind,SIZE,SIZE);g.glFramebufferRenderbuffer(g.GL_FRAMEBUFFER,target,g.GL_RENDERBUFFER,rb)
            if g.glCheckFramebufferStatus(g.GL_FRAMEBUFFER)!=g.GL_FRAMEBUFFER_COMPLETE:raise RuntimeError('framebuffer')
            g.glUseProgram(prog);g.glViewport(0,0,SIZE,SIZE);g.glEnable(g.GL_DEPTH_TEST);g.glDepthFunc(g.GL_LEQUAL);g.glDisable(g.GL_DITHER)
            g.glBindVertexArray(vao);g.glBindBuffer(g.GL_ARRAY_BUFFER,bufs[0])
            points=np.float32([[-.32,-.31],[.32,-.31],[.32,.30],[-.32,-.31],[.32,.30],[-.32,.30],[-.13,-.05],[.12,-.04],[0,.12],[-.12,-.04],[.13,-.05],[0,.12]])
            g.glBufferData(g.GL_ARRAY_BUFFER,points.nbytes,points,g.GL_STATIC_DRAW);g.glEnableVertexAttribArray(0);g.glVertexAttribPointer(0,2,g.GL_FLOAT,False,8,None)
            g.glBindBuffer(g.GL_ARRAY_BUFFER,bufs[1])
            for loc in range(1,7):
                g.glEnableVertexAttribArray(loc);g.glVertexAttribPointer(loc,1 if loc==6 else 2,g.GL_FLOAT,False,44,ctypes.c_void_p((loc-1)*8));g.glVertexAttribDivisor(loc,1)
            for n in (1,16,64):
                for stagger in (False,True):
                    local=[]
                    for bake in (False,True):
                        name=f'{n}-{"stagger" if stagger else "sync"}-{"bake" if bake else "live"}';data=native(n,stagger,bake)
                        if data['builders']!=(2*n if stagger else 2):raise AssertionError('unexpected cache reuse')
                        if data['maxLiveVsBake']>2e-5:raise AssertionError('authored bake/world reference diverged')
                        passes=[submit(g,prog,bufs[1],data,p) for p in range(4)]
                        covered=[x[:,:,3]>0 for x in passes]
                        if not np.array_equal(covered[0],covered[1]) or not np.array_equal(covered[0],covered[3]) or np.array_equal(covered[0],covered[2]):raise AssertionError('pass pose/lighting mismatch')
                        # Compare colored (ear) pixels against values computed directly from the native transforms.
                        # A still body writes exactly neutral; a one-code rounding of neutral does not prove motion.
                        motion=passes[3][:,:,:2].astype(np.int32);legs=passes[0][:,:,0]>235
                        actual={tuple(pair) for pair in motion[legs].tolist()}
                        expected=set();cell=.87/math.isqrt(n)
                        for pair in data['samples']:
                            old,new=(np.asarray(x).reshape(5,2) for x in pair)
                            for ear in (2,4):
                                rgb=np.rint(255*np.clip(.5+(new[ear]-old[ear])*cell*16,0,1)).astype(int);expected.add(tuple(rgb))
                        if not actual or any(min(max(abs(x-u),abs(y-v)) for u,v in expected)>1 for x,y in actual):raise AssertionError('wrong ear velocity vector')
                        span=int(abs(motion[legs]-128).max())
                        if span<2:raise AssertionError('no distinguishable motion at RGBA8 precision')
                        counts=[int(m.sum()) for m in covered];grid=math.isqrt(n)
                        for i in range(n):
                            x=int((i%grid+.5)*SIZE/grid);y=int((i//grid+.5)*SIZE/grid)
                            expected=round(((-.6+.7*(i+1)/n)*.5+.5)*255)
                            if abs(int(passes[1][y,x,0])-expected)>1:raise AssertionError('depth sample disagrees with assigned z')
                        records.append({**{k:v for k,v in data.items() if k!='samples'},'id':name,'pixels':counts,'motionPeakCodesFromNeutral':span})
                        local.append(passes)
                        if n==16 and stagger and not bake:sheets=passes
                    if any(not np.array_equal(a,b) for a,b in zip(*local)):raise AssertionError('live/baked pixels differ on the authored aligned linear fixture')
        finally:
            g.glDeleteBuffers(2,bufs);g.glDeleteVertexArrays(1,[vao]);g.glDeleteFramebuffers(1,[fb]);g.glDeleteRenderbuffers(2,rbs);g.glDeleteProgram(prog)
    sheet=Image.new('RGB',(4*SIZE,SIZE+21),'#142333');d=ImageDraw.Draw(sheet)
    for i,(label,frame) in enumerate(zip(('Color','Depth','Light-view silhouette','Motion vectors'),sheets)):
        sheet.paste(Image.fromarray(frame[::-1,:,:3]),(i*SIZE,0));d.text((i*SIZE+6,SIZE+3),label,fill='white')
    sheet.save(out/'passes.png')
    (out/'report.json').write_text(json.dumps({'backend':backend,'physical':False,'viewport':[SIZE,SIZE],'draws':len(records)*4,'records':records},indent=2)+'\n')
    print('Case D',backend,len(records),'schedules × 4 actual draws; real/baked pixels matched')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True);run(parser.parse_args().out)
