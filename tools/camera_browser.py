"""Pixel measurements for world-space zoom, dolly and shallow focus, with no reference geometry sent to the browser."""
import argparse,io,functools,http.server,threading,json
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from tools.routing import ROOT
from tools.vector_browser import Quiet
def run(chrome,out):
 out=Path(out);out.mkdir(parents=True,exist_ok=True);rows={};imgs={};errors=[];blocked=[]
 with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT))) as srv,sync_playwright() as p:
  th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();port=srv.server_port
  b=p.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
  ctx=b.new_context(viewport={'width':900,'height':700},device_scale_factor=1)
  def route(r):
   u=urlsplit(r.request.url)
   if u.hostname=='127.0.0.1' and u.port==port:r.continue_()
   else:blocked.append(r.request.url);r.abort()
  ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(f'http://127.0.0.1:{port}/lab/camera.html')
  box=page.locator('#frame');page.wait_for_function("document.getElementById('meta').textContent.includes('glError')")
  try:
   for take in ('Wide','Zoom','Dolly','Near focus','Far focus','Obstacles','Shake','Reduced motion','Hard cut'):
    page.locator('#take').select_option(label=take);m=json.loads(page.locator('#meta').inner_text());assert m['glError']==0
    pic=Image.open(io.BytesIO(box.screenshot())).convert('RGB');raw=np.asarray(pic)[1:-1,1:-1,:].astype(float);imgs[take]=raw.astype('uint8')
    masks=[(raw[:,:,i]>raw[:,:,(i+1)%3]*1.6)&(raw[:,:,i]>raw[:,:,(i+2)%3]*1.6) for i in range(3)]
    bounds=m['actorBounds'];assert min(bounds[:2])>=.08 and max(bounds[2:])<=.92,(take,bounds)
    # Actual warm and teal character markers, excluding primary-colour focus targets and the uniform floor.
    warm=(raw[:,:,0]>173)&(raw[:,:,1]>120)&(raw[:,:,2]<160)&(raw[:,:,0]>raw[:,:,1]*1.12)
    teal=(raw[:,:,0]<140)&(raw[:,:,1]>159)&(raw[:,:,2]>140)&(raw[:,:,1]<raw[:,:,2]*1.3)
    ys,xs=np.nonzero(warm|teal);assert len(xs)>60 and min(xs.min()/640,ys.min()/360,(639-xs.max())/640,(359-ys.max())/360)>.055,(take,len(xs))
    m['actorPixelBounds']=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]
    entries=[]
    for i,mask in enumerate(masks):
     bright=mask&(raw[:,:,i]>180);soft=mask&(raw[:,:,i]>60)&(raw[:,:,i]<180);y,x=np.where(bright)
     # Some marks intentionally leave frame on an obstruction or hard cut. Never claim those measurements passed.
     entries.append(None if not len(x) else dict(center=[float(x.mean()),float(y.mean())],width=int(np.ptp(x)+1),height=int(np.ptp(y)+1),edgePixels=int(soft.sum()),solidPixels=int(bright.sum())))
    rows[take]=dict(metadata=m,observed=entries)
   # Green marker is at a different depth from red. Optical zoom scales their separation by one constant; camera translation does not.
   for take in ['Wide','Zoom','Dolly','Near focus','Far focus','Reduced motion']:
    for i,e in enumerate(rows[take]['observed']):
     assert e is not None,(take,i)
     px=np.asarray(rows[take]['metadata']['coordinates'][i][:2])*[640,360]-.5
     assert np.linalg.norm(px-e['center'])<1.5,(take,i,px,e['center'])
   rwidth=lambda name,i:rows[name]['observed'][i]['width']
   assert rwidth('Zoom',1)>rwidth('Wide',1) and rwidth('Dolly',0)>rwidth('Wide',0)
   assert rows['Near focus']['observed'][0]['edgePixels']<rows['Far focus']['observed'][0]['edgePixels'] and rows['Far focus']['observed'][2]['edgePixels']<rows['Near focus']['observed'][2]['edgePixels']
   assert np.array_equal(imgs['Wide'],imgs['Reduced motion']) and not np.array_equal(imgs['Wide'],imgs['Shake'])
   assert rows['Obstacles']['metadata']['hit'] is not None and rows['Hard cut']['metadata']['velocity']==[0,0,0]
   page.locator('#take').select_option(label='Wide');page.locator('#play').click();page.wait_for_function("JSON.parse(document.getElementById('meta').textContent).animatedFrame>=4");page.locator('#play').click()
   animated=np.asarray(Image.open(io.BytesIO(box.screenshot())).convert('RGB'))[1:-1,1:-1,:];changed=int(np.any(animated!=imgs['Wide'],axis=2).sum());assert changed>50 and not errors and not blocked
   stats=dict(browser=b.version,takes=rows,animatedChangedPixels=changed,reducedMotionVsWide=max(int(np.abs(imgs['Wide'].astype(int)-imgs['Reduced motion']).max()),0),scope='Actual WebGL2 on cloud SwiftShader. Depth-of-field is a finite software/GPU point-spread proxy, not a physically calibrated photographic lens.')
  finally:ctx.close();b.close();srv.shutdown();th.join()
 pane=Image.new('RGB',(3*320,3*202),'#16272c');draw=ImageDraw.Draw(pane)
 for j,(name,raw) in enumerate(imgs.items()):
  x=(j%3)*320;y=(j//3)*202;pane.paste(Image.fromarray(raw).resize((320,180)),(x,y+22));draw.text((x+5,y+4),name,fill='#d2e7bd')
 pane.save(out/'takes.webp',lossless=True);(out/'report.json').write_text(json.dumps(stats,indent=2)+'\n');print(json.dumps({k:r['observed'] for k,r in rows.items() if k in ('Wide','Near focus','Far focus')})[:1600])
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--chrome',type=Path,required=True);a.add_argument('--out',type=Path,required=True);v=a.parse_args();run(v.chrome,v.out)
