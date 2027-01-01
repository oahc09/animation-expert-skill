"""Probe full original glTF geometry against CPU-baked positions on a real GLES3 context.
Outputs reflect this process and backend only. No real-device frame budget implication."""
import argparse,ctypes,json,math,os,subprocess,tempfile,time
from contextlib import contextmanager
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.full_pose_payloads import payloads
from tools.gles_skin_probe import ROOT,context
from tools.gles_pass_timer import PassTimer
S=512
def run(asset,out,transport):
 from OpenGL import GL as g
 from OpenGL.GL import shaders
 if out.exists():raise FileExistsError(out)
 out.mkdir(parents=True);v,idx,pp,bp=payloads(asset);records=[];pairs=[];sheets=[]
 def image(a):return Image.fromarray(a[::-1,:,:3])
 with tempfile.TemporaryDirectory() as tmp,contextmanager(context)():
  tmp=Path(tmp)
  backend=g.glGetString(g.GL_RENDERER).decode();version=g.glGetString(g.GL_VERSION).decode()
  maxwidth=int(g.glGetIntegerv(g.GL_MAX_TEXTURE_SIZE))
  if maxwidth<max(pp.shape[1],bp.shape[1]):raise RuntimeError('pose texture width unsupported')
  p=g.glCreateProgram()
  for suffix,kind in [('vert',g.GL_VERTEX_SHADER),('frag',g.GL_FRAGMENT_SHADER)]:
   sh=shaders.compileShader((ROOT/('adapters/gles/full_character.'+suffix)).read_text(),kind);g.glAttachShader(p,sh);g.glDeleteShader(sh)
  varying=ctypes.create_string_buffer(b'world');ptr=(ctypes.POINTER(ctypes.c_char)*1)(ctypes.cast(varying,ctypes.POINTER(ctypes.c_char)))
  g.glTransformFeedbackVaryings(p,1,ptr,g.GL_INTERLEAVED_ATTRIBS);g.glLinkProgram(p)
  if not g.glGetProgramiv(p,g.GL_LINK_STATUS):raise RuntimeError(g.glGetProgramInfoLog(p))
  g.glUseProgram(p);loc=lambda s:g.glGetUniformLocation(p,s)
  def ui(k,val):g.glUniform1i(loc(k),int(val))
  ui('poses',0);ui('lightDepth',1)
  va,vg=map(int,g.glGenVertexArrays(2));b,ib,bg=map(int,g.glGenBuffers(3))
  g.glBindVertexArray(va);g.glBindBuffer(g.GL_ARRAY_BUFFER,b);g.glBufferData(g.GL_ARRAY_BUFFER,v.nbytes,v,g.GL_STATIC_DRAW)
  for j,(offset,size) in enumerate([(0,3),(3,3),(6,4),(10,4),(14,3),(17,3),(20,3)]):
   g.glEnableVertexAttribArray(j);g.glVertexAttribPointer(j,size,g.GL_FLOAT,False,92,ctypes.c_void_p(4*offset))
  g.glBindBuffer(g.GL_ELEMENT_ARRAY_BUFFER,ib);g.glBufferData(g.GL_ELEMENT_ARRAY_BUFFER,idx.nbytes,idx,g.GL_STATIC_DRAW)
  g.glBindVertexArray(vg);g.glBindBuffer(g.GL_ARRAY_BUFFER,bg)
  floor=np.float32([[-3.9,-.16,-2.9],[3.9,-.16,-2.9],[3.9,-.16,2.9],[-3.9,-.16,-2.9],[3.9,-.16,2.9],[-3.9,-.16,2.9]])
  g.glBufferData(g.GL_ARRAY_BUFFER,floor.nbytes,floor,g.GL_STATIC_DRAW);g.glEnableVertexAttribArray(0);g.glVertexAttribPointer(0,3,g.GL_FLOAT,False,12,None)
  def target(floating=False):
   fb=int(g.glGenFramebuffers(1));tex=int(g.glGenTextures(1));depth=int(g.glGenRenderbuffers(1))
   g.glBindTexture(g.GL_TEXTURE_2D,tex)
   for key,val in [(g.GL_TEXTURE_MIN_FILTER,g.GL_NEAREST),(g.GL_TEXTURE_MAG_FILTER,g.GL_NEAREST),(g.GL_TEXTURE_WRAP_S,g.GL_CLAMP_TO_EDGE),(g.GL_TEXTURE_WRAP_T,g.GL_CLAMP_TO_EDGE)]:g.glTexParameteri(g.GL_TEXTURE_2D,key,val)
   g.glTexImage2D(g.GL_TEXTURE_2D,0,g.GL_RGBA16F if floating else g.GL_RGBA8,S,S,0,g.GL_RGBA,g.GL_HALF_FLOAT if floating else g.GL_UNSIGNED_BYTE,None);g.glBindFramebuffer(g.GL_FRAMEBUFFER,fb)
   g.glFramebufferTexture2D(g.GL_FRAMEBUFFER,g.GL_COLOR_ATTACHMENT0,g.GL_TEXTURE_2D,tex,0)
   g.glBindRenderbuffer(g.GL_RENDERBUFFER,depth);g.glRenderbufferStorage(g.GL_RENDERBUFFER,g.GL_DEPTH_COMPONENT24,S,S);g.glFramebufferRenderbuffer(g.GL_FRAMEBUFFER,g.GL_DEPTH_ATTACHMENT,g.GL_RENDERBUFFER,depth)
   if g.glCheckFramebufferStatus(g.GL_FRAMEBUFFER)!=g.GL_FRAMEBUFFER_COMPLETE:raise RuntimeError('incomplete framebuffer')
   return fb,tex,depth
  shadow=target();screen=target();speed=target(True);pose=int(g.glGenTextures(1));g.glBindTexture(g.GL_TEXTURE_2D,pose)
  for k in (g.GL_TEXTURE_MIN_FILTER,g.GL_TEXTURE_MAG_FILTER):g.glTexParameteri(g.GL_TEXTURE_2D,k,g.GL_NEAREST)
  g.glViewport(0,0,S,S);g.glEnable(g.GL_DEPTH_TEST);g.glDepthFunc(g.GL_LEQUAL);g.glDisable(g.GL_DITHER)
  def read(floating):return np.frombuffer(g.glReadPixels(0,0,S,S,g.GL_RGBA,g.GL_FLOAT if floating else g.GL_UNSIGNED_BYTE),np.float32 if floating else np.uint8).reshape(S,S,4).copy()
  feedback=int(g.glGenBuffers(1))
  def vertices(n,stag,fr):
   order=np.arange(1,n+1) if stag else np.full(n,19)
   errors=[]
   for prev in (True,False):
    indices=order-int(prev);sel=np.ascontiguousarray(fr,np.int32).copy()
    if prev:sel[:,1]=sel[:,0]
    g.glUniform2iv(loc('framePair[0]'),n,sel);ui('ground',0);ui('passID',0);g.glBindVertexArray(va)
    g.glBindBuffer(g.GL_TRANSFORM_FEEDBACK_BUFFER,feedback);nbytes=12*len(v)*n
    g.glBufferData(g.GL_TRANSFORM_FEEDBACK_BUFFER,nbytes,None,g.GL_STREAM_READ)
    g.glBindBufferBase(g.GL_TRANSFORM_FEEDBACK_BUFFER,0,feedback);g.glEnable(g.GL_RASTERIZER_DISCARD);g.glBeginTransformFeedback(g.GL_POINTS)
    g.glDrawArraysInstanced(g.GL_POINTS,0,len(v),n);g.glEndTransformFeedback();g.glDisable(g.GL_RASTERIZER_DISCARD)
    addr=g.glMapBufferRange(g.GL_TRANSFORM_FEEDBACK_BUFFER,0,nbytes,g.GL_MAP_READ_BIT)
    if not addr:raise RuntimeError('vertex readback inaccessible')
    points=np.frombuffer(ctypes.string_at(addr,nbytes),np.float32).reshape(n,len(v),3)
    if not g.glUnmapBuffer(g.GL_TRANSFORM_FEEDBACK_BUFFER):raise RuntimeError('vertex readback invalid')
    err=np.linalg.norm(points-bp[indices,:,:3],axis=2);maximum=float(err.max())
    if not np.isfinite(maximum) or maximum>1e-5:raise AssertionError(('actual vertex vs independent CPU world',n,prev,maximum))
    errors.append(maximum)
   return {'previousMaxWorldDistance':errors[0],'currentMaxWorldDistance':errors[1],'verticesRead':2*n*len(v)}
  timer=PassTimer(g)
  def renders(n,shadows=True,frozen=False):
   frames={};times={}
   for mode in [2,0,1,3]:
    light=mode==2;g.glBindFramebuffer(g.GL_FRAMEBUFFER,(shadow if light else (speed if mode==3 else screen))[0])
    g.glActiveTexture(g.GL_TEXTURE1);g.glBindTexture(g.GL_TEXTURE_2D,0 if light else shadow[1]);g.glActiveTexture(g.GL_TEXTURE0)
    ui('passID',mode);ui('shadows',shadows);ui('frozen',frozen)
    timer.begin();g.glClearColor(*( (1,1,1,0) if light else ((0,0,0,0) if mode==3 else (.075,.10,.13,0)) ));g.glClear(g.GL_COLOR_BUFFER_BIT|g.GL_DEPTH_BUFFER_BIT)
    if mode==0:
     ui('ground',1);g.glBindVertexArray(vg);g.glDrawArraysInstanced(g.GL_TRIANGLES,0,6,n)
    ui('ground',0);g.glBindVertexArray(va);g.glDrawElementsInstanced(g.GL_TRIANGLES,idx.size,g.GL_UNSIGNED_INT,None,n)
    timer.end();frames[mode]=read(mode==3);times[mode]=timer.elapsed()
   return frames,times
  for bake,raw in enumerate([pp,bp]):raw.tofile(tmp/f'src-{bake}')
  for n in (1,16,64):
   grid=math.isqrt(n);ui('grid',grid)
   for stag in (False,True):
    last=None
    for bake,raw in enumerate([pp,bp]):
     req={'baked':bool(bake),'stagger':stag,'count':n,'rowBytes':raw[0].nbytes,'frameCount':len(raw)}
     (tmp/'r.json').write_text(json.dumps(req));subprocess.run([str(transport),str(tmp/'r.json'),str(tmp/f'src-{bake}'),str(tmp/'pack'),str(tmp/'record')],check=True)
     d=json.loads((tmp/'record').read_text());fr=d.pop('instancePairs')
     expected=n+1 if stag else 2
     if (d['rows'],d['misses'],d['hits'],d['bypassOracleReads'])!=(expected,expected,8*n-expected,8*n):raise AssertionError(d)
     packed=np.fromfile(tmp/'pack','float32').reshape(-1,raw.shape[1],4)
     g.glTexImage2D(g.GL_TEXTURE_2D,0,g.GL_RGBA32F,raw.shape[1],len(packed),0,g.GL_RGBA,g.GL_FLOAT,packed)
     g.glUniform2iv(loc('framePair[0]'),n,np.ascontiguousarray(fr,np.int32));ui('baked',bake)
     d['transformFeedback']=vertices(n,stag,fr)
     renders(n) # warm up the query and shader; never use the first draw as a steady measurement
     t=time.perf_counter();f,ns=renders(n);elapsed=(time.perf_counter()-t)*1000
     a=f[0][:,:,3]==255;dep=f[1][:,:,3]==255;vel=f[3][:,:,3]==1;cast=f[2][:,:,3]==255
     if not (np.array_equal(a,vel) and np.array_equal(dep,vel)):raise AssertionError('camera silhouette differs')
     cells=[int(a[(i//grid)*S//grid:((i//grid)+1)*S//grid,(i%grid)*S//grid:((i%grid)+1)*S//grid].sum()) for i in range(n)]
     if min(cells)<4:raise AssertionError('empty character')
     neg,_=renders(n,False,True)
     change=np.any(f[0]!=neg[0],axis=2)
     if not change.any() or np.any(change&(f[0][:,:,3]!=128)) or not np.array_equal(f[1],neg[1]) or not np.array_equal(f[2],neg[2]):raise AssertionError('shadow receiver isolation')
     stationary=neg[3][:,:,:2][vel];motion=np.max(abs(f[3][:,:,:2]),axis=2)*S/2
     if np.any(stationary!=0) or np.max(motion[vel])<1/32:raise AssertionError(('float pixel motion isolation',n,stag,bake,float(motion[vel].max())))
     d.update(count=n,stagger=stag,baked=bool(bake),actorPixels=int(a.sum()),minActorPixelsPerCell=min(cells),lightViewCasterPixels=int(cast.sum()),receiverShadowPixels=int(change.sum()),pixelsMovingOverOneThirtySecond=int((motion[vel]>1/32).sum()),maximumPixelMotion=float(motion[vel].max()),submitAndReadbackMs=round(elapsed,2),glesElapsedNsByPass={k:ns[i] for i,k in enumerate(["colour","depth","shadow","velocity"])},cacheHitFraction=d["hits"]/(d["hits"]+d["misses"]),uniqueMatrixWrites=0 if bake else (raw.shape[1]-1)//4*expected,uniqueBakedVertexWrites=raw.shape[1]*expected if bake else 0,poseUploadBytes=int(packed.nbytes),nominalCurrentAttachmentBytes=S*S*(4+4+8+3*3),meshAndGroundBufferBytes=int(v.nbytes+idx.nbytes+floor.nbytes))
     records.append(d)
     if last is not None:
      dif={};names=['colour','depth','lightDepth','velocity']
      for m in range(4):
       if m==3:
        liveMask=last[m][:,:,3]>0;bakeMask=f[m][:,:,3]>0;common=liveMask&bakeMask
        deltaV=(np.abs(f[m][:,:,:2]-last[m][:,:,:2])*S/2)[common];edge=int((liveMask!=bakeMask).sum())
        dif[names[m]]={'overOneThirtySecondPixel':int((deltaV.max(axis=1)>1/32).sum()),'maximumPixelDifference':float(deltaV.max()),'differentCoveragePixels':edge}
        if edge>int(S*S*.001) or deltaV.mean()>.01:raise AssertionError(('float motion oracle divergence',dif))
        continue
       delta=np.abs(f[m].astype(int)-last[m].astype(int));dif[names[m]]={'pixelsDiffGt1':int((delta.max(2)>1).sum()),'maxCode':int(delta.max()),'meanAbsoluteCode':float(delta.mean())}
       if (delta.max(2)>1).sum()>int(S*S*.001) or delta.mean()>.1:raise AssertionError(('palette/geometry divergence',n,stag,m,dif))
      pairs.append(dict(count=n,stagger=stag,differences=dif))
     last=f
     if not bake and ((n==1 and not stag) or (n in (16,64) and stag)):sheets.append((n,stag,f))
  timer.close()
  if g.glGetError()!=g.GL_NO_ERROR:raise RuntimeError('GLES error')
  # All GL objects belong solely to this short-lived dedicated context and die on context destruction.
 canvas=Image.new('RGB',(4*256,3*284),(20,28,35));dr=ImageDraw.Draw(canvas)
 for row,(n,stag,f) in enumerate(sheets):
  for m,label in enumerate(['material + receiver','camera depth','light-space depth','pose velocity']):
   display=f[m] if m!=3 else np.asarray(np.clip(np.dstack((.5+8*f[m][:,:,:2],np.full((S,S),.5)))*255,0,255),np.uint8)
   canvas.paste(image(display).resize((256,256)),(256*m,row*284+24));dr.text((256*m+4,row*284+4),f'{n} actors | {label}',fill='white')
 canvas.save(out/'passes.webp',lossless=True)
 report={'schema':'animation-full-gltf-gles-passes-v1','backend':backend,'version':version,'size':S,'vertices':len(v),'triangles':len(idx),'primitives':19,'paletteTexelsPerPose':int(pp.shape[1]),'bakedTexelsPerPose':int(bp.shape[1]),'staticMeshBuffers':v.nbytes+idx.nbytes,'sourceClip':'Dance','sourceMorphChannels':'3 registered, authored sampled weights all zero; not an animated-face test','frameRowsAvailable':65,'records':records,'liveVsIndependentBaked':pairs,'limits':['software Mesa host only; no mobile GPU/thermal/driver counters','submitAndReadbackMs includes four synchronous readbacks; per-pass elapsed query excludes readback and is a software backend measurement, not physical GPU time','attachment storage is format-derived before driver padding; no hardware VRAM claim','cache payload counters exclude allocator, graphics driver or render-target overhead']}
 (out/'pass-report.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--transport',type=Path,required=True);a=p.parse_args();run(a.asset,a.output,a.transport.resolve())
