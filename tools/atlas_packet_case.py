"""Same genuine native packets -> independent GLES3 and shipped TS browser adapter -> full RGBA8 readbacks."""
from tools.gpu_packet_contract import upload_contract
import argparse,base64,ctypes,functools,http.server,json,threading
from contextlib import contextmanager
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from tools.atlas_packet_oracle import CLEAR,cases,caseid,expected,export,page
from tools.gles_skin_probe import context,ROOT
from tools.vector_browser import Quiet
def native(plates):
 from OpenGL import GL as g
 from OpenGL.GL import shaders
 with contextmanager(context)():
  renderer=g.glGetString(g.GL_RENDERER).decode();p=shaders.compileProgram(*[shaders.compileShader((ROOT/('adapters/gles/atlas_packet.'+s)).read_text(),t) for s,t in [('vert',g.GL_VERTEX_SHADER),('frag',g.GL_FRAGMENT_SHADER)]],validate=False)
  g.glUseProgram(p);g.glUniform1i(g.glGetUniformLocation(p,'page'),0);g.glUniform2f(g.glGetUniformLocation(p,'extent'),32.,32.)
  va=int(g.glGenVertexArrays(1));vb=int(g.glGenBuffers(1));fb=int(g.glGenFramebuffers(1));rb=int(g.glGenRenderbuffers(1));tx=list(map(int,g.glGenTextures(2)))
  g.glBindFramebuffer(g.GL_FRAMEBUFFER,fb);g.glBindRenderbuffer(g.GL_RENDERBUFFER,rb);g.glRenderbufferStorage(g.GL_RENDERBUFFER,g.GL_RGBA8,32,32);g.glFramebufferRenderbuffer(g.GL_FRAMEBUFFER,g.GL_COLOR_ATTACHMENT0,g.GL_RENDERBUFFER,rb)
  if g.glCheckFramebufferStatus(g.GL_FRAMEBUFFER)!=g.GL_FRAMEBUFFER_COMPLETE:raise RuntimeError('framebuffer')
  g.glBindVertexArray(va);g.glBindBuffer(g.GL_ARRAY_BUFFER,vb)
  for i,(sz,ofs) in enumerate(((2,0),(2,2),(4,4),(4,8))):
   g.glEnableVertexAttribArray(i);g.glVertexAttribPointer(i,sz,g.GL_FLOAT,False,48,ctypes.c_void_p(ofs*4))
  g.glDisable(g.GL_CULL_FACE);g.glDisable(g.GL_DEPTH_TEST);g.glDisable(g.GL_DITHER);g.glEnable(g.GL_BLEND);g.glViewport(0,0,32,32)
  result={}
  for c in cases():
   for k,t in enumerate(tx):
    tex=page('AB'[k],c['orientation'],c['pma']);g.glBindTexture(g.GL_TEXTURE_2D,t);g.glTexImage2D(g.GL_TEXTURE_2D,0,g.GL_RGBA8,16,16,0,g.GL_RGBA,g.GL_UNSIGNED_BYTE,tex)
    for flag in (g.GL_TEXTURE_MIN_FILTER,g.GL_TEXTURE_MAG_FILTER):g.glTexParameteri(g.GL_TEXTURE_2D,flag,g.GL_NEAREST)
   g.glClearColor(*(CLEAR.astype(float)/255));g.glClear(g.GL_COLOR_BUFFER_BIT)
   factors={'over':(g.GL_ONE,g.GL_ONE_MINUS_SRC_ALPHA),'add':(g.GL_ONE,g.GL_ONE),'multiply':(g.GL_DST_COLOR,g.GL_ONE_MINUS_SRC_ALPHA),'screen':(g.GL_ONE,g.GL_ONE_MINUS_SRC_COLOR)}
   g.glUniform1i(g.glGetUniformLocation(p,'inputPMA'),c['pma']);g.glUniform1f(g.glGetUniformLocation(p,'inheritedOpacity'),.45 if c['nested'] else 1.)
   for pk in plates[('mirror' if c['mirror'] else 'normal')+'-'+c['orientation']]['packets']:
    op={'base':'over','veil':'add','rim':'multiply','badge':'screen'}[pk['slots'][0]] if c['blend']=='mixed' else c['blend']
    g.glBlendFuncSeparate(*factors[op],g.GL_ONE,g.GL_ONE_MINUS_SRC_ALPHA)
    g.glBindTexture(g.GL_TEXTURE_2D,tx['AB'.index(pk['texture'])]);raw=np.ascontiguousarray(pk['data'],np.float32);g.glBufferData(g.GL_ARRAY_BUFFER,raw.nbytes,raw,g.GL_STREAM_DRAW);g.glDrawArrays(g.GL_TRIANGLES,0,len(raw))
   im=np.frombuffer(g.glReadPixels(0,0,32,32,g.GL_RGBA,g.GL_UNSIGNED_BYTE),np.uint8).reshape(32,32,4).copy();result[caseid(c)]=im
  if g.glGetError():raise RuntimeError('GLES error')
  return renderer,result
def browser(chrome):
 with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT))) as srv,sync_playwright() as pw:
  th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();port=srv.server_port
  b=pw.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
  ctx=b.new_context(viewport={'width':720,'height':660});p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  p.route('**/*',lambda route:route.continue_() if route.request.url.startswith(f'http://127.0.0.1:{port}/') else route.abort())
  try:
   p.goto(f'http://127.0.0.1:{port}/lab/atlas.html');p.wait_for_function('window.atlasLab || window.atlasError')
   fail=p.evaluate('window.atlasError');
   if fail:raise RuntimeError(fail)
   def pixels(c,bad=False):
    s=p.evaluate('([c,bad])=>btoa(String.fromCharCode(...window.atlasLab.draw(c,bad)))',[c,bad])
    return np.frombuffer(base64.b64decode(s),np.uint8).reshape(32,32,4)
   res={caseid(c):pixels(c) for c in cases()}
   normal=next(cases());mut=pixels(normal,True);reorder=int(np.any(mut!=res[caseid(normal)],axis=2).sum())
   if not reorder:raise AssertionError('reference plate does not detect wrong order')
   for sel in ['#nested','#mirror','#pma']:p.locator(sel).check()
   p.select_option('#orientation','cw');p.select_option('#blend','screen');status=p.locator('#info').inner_text()
   if 'screen' not in status or '0.45' not in status or errors:raise AssertionError((status,errors))
   cycle=p.evaluate("""async()=>{const g=document.getElementById('art').getContext('webgl2');
    const [v,f,fixture,src,oracle]=await Promise.all([fetch('../adapters/gles/atlas_packet.vert').then(x=>x.text()),fetch('../adapters/gles/atlas_packet.frag').then(x=>x.text()),fetch('../fixtures/rig/atlas-packet-plates.json').then(x=>x.json()),import('../adapters/web/dist/atlas-packets.js'),import('../tools/atlas-lifecycle-oracle.mjs')]);return oracle.verifyLifecycle(g,v,f,fixture,src.AtlasPackets);}""")
   return {'resourceLifecycle':cycle,'version':b.version,'renderer':p.evaluate('window.atlasLab.renderer'),'reorderedPixels':reorder,'interactiveLabel':status},res
  finally:b.close();srv.shutdown()
def run(chrome,exe,out):
 if out.exists():raise FileExistsError(out)
 out.mkdir(parents=True);plates=export(exe)
 canonical={k:upload_contract(v) for k,v in json.loads((ROOT/'fixtures/rig/atlas-packet-plates.json').read_text()).items()}
 if {k:upload_contract(v) for k,v in plates.items()}!=canonical:raise AssertionError('shipped packet GPU stream no longer reproduces from native')
 renderer,gpu=native(plates);wb,web=browser(chrome);rows=[];selected=[]
 for c in cases():
  k=caseid(c);ref=expected(c);a=gpu[k];b=web[k];diff=lambda x,y:np.abs(x.astype('int16')-y.astype('int16'))
  da,db,dc=diff(a,ref),diff(b,ref),diff(a,b)
  rg=caseid({**c,'orientation':'upright'});mg=caseid({**c,'mirror':False})
  if not all(np.array_equal(source[k],source[rg]) for source in (gpu,web)):raise AssertionError(('stored rotation leaked',k))
  if c['mirror'] and not all(np.array_equal(source[k],source[mg][:,::-1]) for source in (gpu,web)):raise AssertionError(('mirror changed pixel policy',k))
  r=dict(case=k,nativeVsOracleMax=int(da.max()),webVsOracleMax=int(db.max()),crossRendererMax=int(dc.max()),maxCoverageMismatch=int(np.any(np.any(a!=CLEAR,axis=2)!=np.any(ref!=CLEAR,axis=2)) or np.any(np.any(b!=CLEAR,axis=2)!=np.any(ref!=CLEAR,axis=2))));rows.append(r)
  if max(da.max(),db.max(),dc.max())>3 or r['maxCoverageMismatch']:raise AssertionError((r,ref[np.unravel_index(da.argmax(),da.shape)[:2]],a[np.unravel_index(da.argmax(),da.shape)[:2]]))
  if not c['mirror'] and c['orientation']=='cw' and c['pma'] and c['nested'] and c['blend']!='mixed':selected.append((c['blend'],ref,a,b))
 sheet=Image.new('RGB',(4*154,3*164),(23,37,47));dr=ImageDraw.Draw(sheet)
 for i,(blend,*frames) in enumerate(selected):
  for j,im in enumerate(frames):
   sheet.paste(Image.fromarray(im[::-1,:,:3]).resize((144,144),Image.Resampling.NEAREST),(i*154,j*164+18));dr.text((i*154+2,j*164+2),blend+' '+['oracle','GLES','WebGL2'][j],fill='white')
 sheet.save(out/'comparison.webp',lossless=True)
 (out/'report.json').write_text(json.dumps({'gles':renderer,'web':wb,'cases':rows,'uniqueCases':len(rows),'rgbaPixelsPerBackend':1024*len(rows),'boundaries':['fixed-function premultiplied equations; not artistic blend-mode certification','non-MSAA 32x32 nearest atlas, no mobile GPU','source atlas uses positive 90-degree storage rotation, logical bottom-left coordinates']},indent=2)+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--chrome',required=True,type=Path);p.add_argument('--exe',type=Path,required=True);p.add_argument('--output',type=Path,required=True);x=p.parse_args();run(x.chrome,x.exe,x.output)
