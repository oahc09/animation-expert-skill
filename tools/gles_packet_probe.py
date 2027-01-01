"""Native DrawPacket -> actual RGBA8 GLES framebuffer, independent rectangle/texture pixel oracle."""
import argparse
import ctypes
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import numpy as np
from PIL import Image,ImageDraw
from tools.gles_skin_probe import ROOT,context

# Two authored 2×2 straight atlases. Row zero is lower UV in the graphics convention.
A=np.array([[[194,52,60,160],[247,194,70,210]],[[40,144,185,110],[70,194,126,235]]],np.uint8)
B=np.array([[[58,195,197,220],[127,80,206,178]],[[209,165,85,147],[193,92,119,200]]],np.uint8)
PLATES={'checker':A,'inverted':B}

def oracle(mirror):
    ref=np.zeros((32,32,4),np.float64)
    for y in range(32):
        for x in range(32):
            px=(31-x if mirror else x)+.5;py=y+.5
            clip=(2<=px<26 and 2<=py<10) or (2<=px<10 and 2<=py<24)
            order=[(clip,A),(clip and 5<=px<24 and 3<=py<22,B),(clip and 7<=px<22 and 4<=py<22,A),(16<=px<24 and 16<=py<22,B)]
            d=np.zeros(4)
            for draw,atlas in order:
                if not draw:continue
                t=atlas[int((py+2)/40*2),int((px+2)/40*2)]/255.
                a=t[3]*.5;rgb=t[:3]*[.8,1.,.7]+(1-t[:3])*[.04,.03,.05]
                d=np.rint(np.clip(np.r_[rgb*a,a]+d*(1-a),0,1)*255)/255.
            ref[y,x]=d
    return np.rint(ref*255).astype(np.uint8)

def run(out):
    if out.exists():raise FileExistsError('choose a fresh output')
    from OpenGL import GL as g
    from OpenGL.GL import shaders
    out.mkdir(parents=True);allframes=[];records=[]
    with contextmanager(context)():
        backend=g.glGetString(g.GL_RENDERER).decode()
        prog=shaders.compileProgram(*[shaders.compileShader((ROOT/('adapters/gles/draw_packet.'+ext)).read_text(),typ) for ext,typ in [('vert',g.GL_VERTEX_SHADER),('frag',g.GL_FRAGMENT_SHADER)]],validate=False)
        vao=int(g.glGenVertexArrays(1));vbo=int(g.glGenBuffers(1));fb=int(g.glGenFramebuffers(1));ids=list(map(int,g.glGenTextures(3)))
        try:
            g.glBindFramebuffer(g.GL_FRAMEBUFFER,fb);g.glBindTexture(g.GL_TEXTURE_2D,ids[0]);g.glTexImage2D(g.GL_TEXTURE_2D,0,g.GL_RGBA8,32,32,0,g.GL_RGBA,g.GL_UNSIGNED_BYTE,None)
            g.glFramebufferTexture2D(g.GL_FRAMEBUFFER,g.GL_COLOR_ATTACHMENT0,g.GL_TEXTURE_2D,ids[0],0)
            if g.glCheckFramebufferStatus(g.GL_FRAMEBUFFER)!=g.GL_FRAMEBUFFER_COMPLETE:raise RuntimeError('incomplete RGBA8 framebuffer')
            for tex,img in zip(ids[1:],(A,B)):
                g.glBindTexture(g.GL_TEXTURE_2D,tex);g.glTexImage2D(g.GL_TEXTURE_2D,0,g.GL_RGBA8,2,2,0,g.GL_RGBA,g.GL_UNSIGNED_BYTE,img)
                for param in (g.GL_TEXTURE_MIN_FILTER,g.GL_TEXTURE_MAG_FILTER):g.glTexParameteri(g.GL_TEXTURE_2D,param,g.GL_NEAREST)
            g.glUseProgram(prog);g.glUniform1i(g.glGetUniformLocation(prog,'atlas'),0);g.glViewport(0,0,32,32)
            g.glDisable(g.GL_DITHER);g.glDisable(g.GL_CULL_FACE);g.glEnable(g.GL_BLEND);g.glBlendFunc(g.GL_ONE,g.GL_ONE_MINUS_SRC_ALPHA)
            g.glBindVertexArray(vao);g.glBindBuffer(g.GL_ARRAY_BUFFER,vbo)
            for j,(size,offset) in enumerate([(2,0),(2,2),(4,4),(4,8)]):
                g.glEnableVertexAttribArray(j);g.glVertexAttribPointer(j,size,g.GL_FLOAT,False,48,ctypes.c_void_p(offset*4))
            for mirror in (False,True):
                mode='mirror' if mirror else 'normal';g.glClearColor(0,0,0,0);g.glClear(g.GL_COLOR_BUFFER_BIT)
                packets=json.loads(subprocess.check_output([str(ROOT/'out/cpu/packet_replay'),mode]))
                if [x['slots'] for x in packets]!=[['coat'],['veil'],['gloss'],['badge']]:raise ValueError('lost submitted draw order')
                for p in packets:
                    v=np.ascontiguousarray(p['verts'],np.float32);g.glBufferData(g.GL_ARRAY_BUFFER,v.nbytes,v,g.GL_STREAM_DRAW)
                    g.glBindTexture(g.GL_TEXTURE_2D,ids[1 if p['texture']=='checker' else 2]);g.glDrawArrays(g.GL_TRIANGLES,0,len(v))
                pixels=np.frombuffer(g.glReadPixels(0,0,32,32,g.GL_RGBA,g.GL_UNSIGNED_BYTE),np.uint8).reshape(32,32,4).copy()
                ref=oracle(mirror);diff=np.abs(ref.astype('int16')-pixels.astype('int16'))
                if diff.max()>2 or np.any((ref[:,:,3]>0)!=(pixels[:,:,3]>0)):raise AssertionError(f'{mode}: RGBA8 mismatch max={diff.max()} count={np.sum(np.any(diff>2,axis=2))}')
                Image.fromarray(pixels[::-1]).save(out/(mode+'.png'));allframes.append(pixels);records.append({'mode':mode,'maxChannelError':int(diff.max()),'draws':len(packets),'coveragePixels':int((pixels[:,:,3]>0).sum()),'samples':1024})
        finally:
            g.glDeleteFramebuffers(1,[fb]);g.glDeleteTextures(ids);g.glDeleteBuffers(1,[vbo]);g.glDeleteVertexArrays(1,[vao]);g.glDeleteProgram(prog)
    if not np.array_equal(allframes[0][:,::-1],allframes[1]):raise ValueError('mirror changed colour or alpha')
    # Magnified presentation only, not the measured framebuffer.
    sheet=Image.new('RGB',(320,184),'#142333');d=ImageDraw.Draw(sheet)
    for j,pixels in enumerate(allframes):
        img=Image.fromarray(pixels[::-1,:,:3]);sheet.paste(img.resize((160,160),Image.Resampling.NEAREST),(160*j,0));d.text((j*160+5,164),records[j]['mode'],fill='white')
    sheet.save(out/'pair.png')
    (out/'report.json').write_text(json.dumps({'backend':backend,'physical':False,'path':'native draws → GLES3 RGBA8 readback','captures':records},indent=2)+'\n')
    print(backend,records)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);run(p.parse_args().out)
