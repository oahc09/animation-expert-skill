"""Read back actual GL transform feedback. Dedicated temporary EGL context only."""
import argparse
import ctypes as C
import json
import os
from pathlib import Path

import numpy as np
from tools.skin_palette import pack,point

ROOT=Path(__file__).resolve().parents[1]

class NoContext(RuntimeError):
    pass


def context():
    os.environ.setdefault('PYOPENGL_PLATFORM','egl')
    from OpenGL import EGL as E
    d=E.eglGetDisplay(E.EGL_DEFAULT_DISPLAY)
    major,minor=C.c_int(),C.c_int()
    try:E.eglInitialize(d,major,minor)
    except E.EGLError as err:raise NoContext('EGL display unavailable: '+str(err)) from err
    try:
        configs=(E.EGLConfig*1)(); count=C.c_int()
        attrs=(C.c_int*7)(E.EGL_SURFACE_TYPE,E.EGL_PBUFFER_BIT,E.EGL_RENDERABLE_TYPE,0x40,E.EGL_RED_SIZE,8,E.EGL_NONE)
        E.eglChooseConfig(d,attrs,configs,1,count)
        if not count.value:raise NoContext('no EGL GLES3 pbuffer config')
        E.eglBindAPI(E.EGL_OPENGL_ES_API)
        ctx=E.eglCreateContext(d,configs[0],E.EGL_NO_CONTEXT,(C.c_int*3)(E.EGL_CONTEXT_CLIENT_VERSION,3,E.EGL_NONE))
        if not ctx:raise NoContext('GLES3 context unavailable')
        try:
            surf=E.eglCreatePbufferSurface(d,configs[0],(C.c_int*5)(E.EGL_WIDTH,1,E.EGL_HEIGHT,1,E.EGL_NONE))
            if not surf:raise NoContext('pbuffer unavailable')
            try:
                E.eglMakeCurrent(d,surf,surf,ctx)
                yield
            finally:
                E.eglMakeCurrent(d,E.EGL_NO_SURFACE,E.EGL_NO_SURFACE,E.EGL_NO_CONTEXT)
                E.eglDestroySurface(d,surf)
        finally:E.eglDestroyContext(d,ctx)
    finally:E.eglTerminate(d)


def draw(G,width,rows,palette):
    gl=G
    shaders=[];buffers=[];vao=0;program=gl.glCreateProgram()
    try:
        body=(ROOT/'adapters/gles/skin_feedback.vert').read_text().replace('#version 300 es','#version 300 es\n#define SKIN_WIDTH '+str(width),1)
        for kind,src in ((gl.GL_VERTEX_SHADER,body),(gl.GL_FRAGMENT_SHADER,'#version 300 es\nprecision mediump float;out vec4 o;void main(){o=vec4(0.0);}')):
            sh=gl.glCreateShader(kind);shaders.append(sh);gl.glShaderSource(sh,src);gl.glCompileShader(sh)
            if not gl.glGetShaderiv(sh,gl.GL_COMPILE_STATUS):raise RuntimeError('shader: '+str(gl.glGetShaderInfoLog(sh)))
            gl.glAttachShader(program,sh)
        varying=C.create_string_buffer(b'skinPoint');arr=(C.POINTER(C.c_char)*1)(C.cast(varying,C.POINTER(C.c_char)))
        gl.glTransformFeedbackVaryings(program,1,arr,gl.GL_INTERLEAVED_ATTRIBS);gl.glLinkProgram(program)
        if not gl.glGetProgramiv(program,gl.GL_LINK_STATUS):raise RuntimeError('link: '+str(gl.glGetProgramInfoLog(program)))
        gl.glUseProgram(program)
        for j,key in enumerate(('rowX','rowY')):
            loc=gl.glGetUniformLocation(program,key+'[0]')
            if loc<0:raise RuntimeError('inactive palette')
            gl.glUniform3fv(loc,len(palette),np.ascontiguousarray(palette[:,j,:],dtype=np.float32))
        packed=np.stack([pack(r,width,len(palette)) for r in rows])
        vao=int(gl.glGenVertexArrays(1));gl.glBindVertexArray(vao)
        buffers=list(map(int,gl.glGenBuffers(2)))
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER,buffers[0]);gl.glBufferData(gl.GL_ARRAY_BUFFER,packed.nbytes,packed,gl.GL_STATIC_DRAW)
        for k in range(width):
            gl.glEnableVertexAttribArray(k);gl.glVertexAttribPointer(k,4,gl.GL_FLOAT,False,width*16,C.c_void_p(16*k))
        nbytes=len(rows)*8
        gl.glBindBuffer(gl.GL_TRANSFORM_FEEDBACK_BUFFER,buffers[1]);gl.glBufferData(gl.GL_TRANSFORM_FEEDBACK_BUFFER,nbytes,None,gl.GL_STREAM_READ)
        gl.glBindBufferBase(gl.GL_TRANSFORM_FEEDBACK_BUFFER,0,buffers[1]);gl.glEnable(gl.GL_RASTERIZER_DISCARD)
        gl.glBeginTransformFeedback(gl.GL_POINTS);gl.glDrawArrays(gl.GL_POINTS,0,len(rows));gl.glEndTransformFeedback()
        gl.glDisable(gl.GL_RASTERIZER_DISCARD)
        ptr=gl.glMapBufferRange(gl.GL_TRANSFORM_FEEDBACK_BUFFER,0,nbytes,gl.GL_MAP_READ_BIT)
        if not ptr:raise RuntimeError('empty feedback map')
        try: result=np.frombuffer(C.string_at(ptr,nbytes),dtype=np.float32).copy().reshape(-1,2)
        finally:
            if not gl.glUnmapBuffer(gl.GL_TRANSFORM_FEEDBACK_BUFFER):raise RuntimeError('feedback invalidated')
        return result,packed
    finally:
        gl.glUseProgram(0)
        if buffers: gl.glDeleteBuffers(len(buffers),buffers)
        if vao: gl.glDeleteVertexArrays(1,[vao])
        for sh in shaders:gl.glDeleteShader(sh)
        gl.glDeleteProgram(program)


def run():
    from contextlib import contextmanager
    rng=np.random.default_rng(42)
    # First two translations give (2,1) in float and a known 128:127 representation.
    palette=np.float32([[[1,0,2],[0,1,0]],[[1,0,0],[0,1,2]],*rng.uniform(-3,3,(7,2,3))])
    rows=[[(0,1,1,0),(1,1,1,0)]]
    for _ in range(63):
        rows.append([(i,float(rng.random()+.01),*map(float,rng.uniform(-4,4,2))) for i in rng.permutation(9).tolist()])
    with contextmanager(context)():
        from OpenGL import GL as g
        result={k:g.glGetString(enum).decode() for k,enum in [('vendor',g.GL_VENDOR),('renderer',g.GL_RENDERER),('version',g.GL_VERSION)]}
        result.update(seed=42,vertices=len(rows),path='EGL/GLES transform feedback (not a screenshot)',cases=[])
        for k in (2,4,8):
            actual,packed=draw(g,k,rows,palette);expected=np.array([point(r,palette,True) for r in packed])
            err=float(np.max(np.abs(actual-expected)))
            corner=[1+256/255,254/255]
            if not np.allclose(actual[0],corner,atol=2e-6) or not np.isfinite(err) or err>2e-5:
                raise AssertionError(f'{k}-wide feedback error {err}; hand oracle {actual[0]} vs {corner}')
            result['cases'].append(dict(width=k,samples=len(rows),maxCoordinateError=err,first=actual[0].tolist()))
        return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);args=ap.parse_args()
    try:
        result=run();code=0;result['status']='PASS'
    except (ImportError,OSError,NoContext) as err:result={'status':'BLOCKED','reason':str(err)};code=3
    except Exception as err:
        # Context availability is not a shader pass; distinguish unsupported platform from comparison failure.
        result={'status':'FAIL','reason':repr(err)};code=1
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result));return code

if __name__=='__main__':raise SystemExit(main())
