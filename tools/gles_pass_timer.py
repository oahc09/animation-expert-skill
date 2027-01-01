"""Read the advertised GLES EXT_disjoint_timer_query via EGL's official extension procedure loader.
Unavailable, overflow and disjoint results stay unknown; these are not physical-device readings."""
import ctypes as C
class PassTimer:
 def __init__(self,gl):
  from OpenGL import EGL
  self.gl=gl;self.q=C.c_uint();self.active=False;self.available=False
  ex=[gl.glGetStringi(gl.GL_EXTENSIONS,i).decode() for i in range(int(gl.glGetIntegerv(gl.GL_NUM_EXTENSIONS)))]
  if 'GL_EXT_disjoint_timer_query' not in ex:return
  def proc(n,*types):
   x=EGL.eglGetProcAddress(n.encode())
   if not x:raise RuntimeError('advertised timer function missing: '+n)
   return C.CFUNCTYPE(None,*types)(x)
  u=C.c_uint
  self.gen=proc('glGenQueriesEXT',C.c_int,C.POINTER(u));self.beginProc=proc('glBeginQueryEXT',u,u)
  self.endProc=proc('glEndQueryEXT',u);self.result=proc('glGetQueryObjectui64vEXT',u,u,C.POINTER(C.c_uint64))
  self.delete=proc('glDeleteQueriesEXT',C.c_int,C.POINTER(u));self.gen(1,C.byref(self.q));self.available=True
 def begin(self):
  if self.available:
   self.disjointBefore=bool(self.gl.glGetIntegerv(0x8FBB));self.beginProc(0x88BF,self.q);self.active=True
 def end(self):
  if self.active:self.endProc(0x88BF);self.active=False
 def elapsed(self):
  if not self.available:return None
  value=C.c_uint64();self.result(self.q,0x8866,C.byref(value))
  if self.disjointBefore or self.gl.glGetIntegerv(0x8FBB) or value.value==0:return None
  return value.value
 def close(self):
  if self.available:self.delete(1,C.byref(self.q));self.available=False
