"""True off-screen GLES3 transform feedback for both SK05 3D transport contracts."""
import ctypes as C
from pathlib import Path
import numpy as np
from tools.skin3d import affine

SHADER=Path(__file__).resolve().parents[1]/'adapters/gles/skin3d_feedback.vert'


class Feedback:
    def __init__(self,gl,width,local):
        self.g=gl;self.width=width;self.local=local;self.program=gl.glCreateProgram();self.sh=[]
        src=SHADER.read_text().replace('#version 300 es',f'#version 300 es\n#define SKIN_WIDTH {width}\n#define JOINT_LOCAL {int(local)}',1)
        try:
            for kind,body in [(gl.GL_VERTEX_SHADER,src),(gl.GL_FRAGMENT_SHADER,'#version 300 es\nprecision mediump float;out vec4 o;void main(){o=vec4(0);} ')]:
                sh=gl.glCreateShader(kind);self.sh.append(sh);gl.glShaderSource(sh,body);gl.glCompileShader(sh)
                if not gl.glGetShaderiv(sh,gl.GL_COMPILE_STATUS):raise RuntimeError(gl.glGetShaderInfoLog(sh))
                gl.glAttachShader(self.program,sh)
            v=C.create_string_buffer(b'outPosition');a=(C.POINTER(C.c_char)*1)(C.cast(v,C.POINTER(C.c_char)))
            gl.glTransformFeedbackVaryings(self.program,1,a,gl.GL_INTERLEAVED_ATTRIBS);gl.glLinkProgram(self.program)
            if not gl.glGetProgramiv(self.program,gl.GL_LINK_STATUS):raise RuntimeError(gl.glGetProgramInfoLog(self.program))
            self.loc=gl.glGetUniformLocation(self.program,'palette[0]')
            if self.loc<0:raise RuntimeError('inactive joint palette')
        except Exception:
            self.close();raise

    def close(self):
        for sh in self.sh:self.g.glDeleteShader(sh)
        self.g.glDeleteProgram(self.program)

    def draw(self,stream,mat):
        gl=self.g;mat=affine(mat);stream.validate(len(mat))
        if self.width!=stream.width or self.local!=stream.local:raise ValueError('wrong shader variant')
        n,k=stream.indices.shape;vao=int(gl.glGenVertexArrays(1));buffers=[];gl.glBindVertexArray(vao)
        def buf(target):
            b=int(gl.glGenBuffers(1));buffers.append(b);gl.glBindBuffer(target,b);return b
        def attrib(loc,data,integer=False,normalized=False):
            data=np.ascontiguousarray(data);buf(gl.GL_ARRAY_BUFFER);gl.glBufferData(gl.GL_ARRAY_BUFFER,data.nbytes,data,gl.GL_STATIC_DRAW)
            typ=gl.GL_UNSIGNED_BYTE if data.dtype==np.uint8 else gl.GL_FLOAT
            gl.glEnableVertexAttribArray(loc)
            if integer:gl.glVertexAttribIPointer(loc,data.shape[1],typ,0,C.c_void_p(0))
            else:gl.glVertexAttribPointer(loc,data.shape[1],typ,normalized,0,C.c_void_p(0))
        try:
            gl.glUseProgram(self.program)
            gl.glUniformMatrix4fv(self.loc,len(mat),False,np.ascontiguousarray(mat.transpose(0,2,1),dtype=np.float32))
            if not self.local:attrib(0,stream.positions)
            for i in range(0,k,4):
                ix=stream.indices[:,i:i+4];w=stream.weights[:,i:i+4]
                if ix.shape[1]<4:ix=np.pad(ix,((0,0),(0,4-ix.shape[1])));w=np.pad(w,((0,0),(0,4-w.shape[1])))
                attrib(1+i//4,ix,integer=True);attrib(3+i//4,w,normalized=True)
            if self.local:
                for j in range(k):attrib(5+j,stream.positions[:,j])
            out=buf(gl.GL_TRANSFORM_FEEDBACK_BUFFER);size=n*12;gl.glBufferData(gl.GL_TRANSFORM_FEEDBACK_BUFFER,size,None,gl.GL_STREAM_READ)
            gl.glBindBufferBase(gl.GL_TRANSFORM_FEEDBACK_BUFFER,0,out);gl.glEnable(gl.GL_RASTERIZER_DISCARD)
            gl.glBeginTransformFeedback(gl.GL_POINTS);gl.glDrawArrays(gl.GL_POINTS,0,n);gl.glEndTransformFeedback()
            p=gl.glMapBufferRange(gl.GL_TRANSFORM_FEEDBACK_BUFFER,0,size,gl.GL_MAP_READ_BIT)
            if not p:raise RuntimeError('missing transform feedback map')
            try:r=np.frombuffer(C.string_at(p,size),np.float32).copy().reshape(-1,3)
            finally:
                if not gl.glUnmapBuffer(gl.GL_TRANSFORM_FEEDBACK_BUFFER):raise RuntimeError('feedback invalidated')
            return r
        finally:
            gl.glDisable(gl.GL_RASTERIZER_DISCARD);gl.glBindBufferBase(gl.GL_TRANSFORM_FEEDBACK_BUFFER,0,0)
            gl.glBindVertexArray(0);gl.glDeleteVertexArrays(1,[vao]);gl.glUseProgram(0)
            if buffers:gl.glDeleteBuffers(len(buffers),buffers)
