"""Run identical character trajectories through official VRM and the independent secondary-motion adapter."""
import argparse,json,hashlib,base64,io,threading,http.server
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
SHA='12c2b97e95e700783a6a550dc0eee2d7880aeedccef9ae67bc4c5a2f0f2631a2'
def run(asset,deps,chrome,out):
    if hashlib.sha256(asset.read_bytes()).hexdigest()!=SHA:raise ValueError('unexpected model bytes')
    if json.loads((deps/'@pixiv/three-vrm/package.json').read_bytes())['version']!='3.7.0' or json.loads((deps/'three/package.json').read_bytes())['version']!='0.186.0':raise ValueError('expected locked official consumer versions')
    if out.exists():raise FileExistsError(out)
    out.mkdir(parents=True);mapping={'/source.vrm':(asset,'application/octet-stream'),'/page.mjs':(ROOT/'tools/vrm-spring-page.mjs','text/javascript'),'/solver.mjs':(ROOT/'adapters/web/vrm-spring.mjs','text/javascript')}
    class Serve(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            path=self.path.split('?')[0];lookup=mapping.get(path)
            if path=='/':raw=b'<script type="importmap">{"imports":{"three":"/deps/three/build/three.module.js","three/addons/":"/deps/three/examples/jsm/"}}</script><script type="module" src="/page.mjs"></script>';mime='text/html'
            elif lookup:raw=lookup[0].read_bytes();mime=lookup[1]
            elif path.startswith('/deps/') and path.endswith('.js'):
                f=(deps/path[6:]).resolve()
                if not f.is_relative_to(deps.resolve()) or not f.is_file():self.send_error(404);return
                raw=f.read_bytes();mime='text/javascript'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    rows=[];images=[]
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Serve) as srv,sync_playwright() as p:
        threading.Thread(target=srv.serve_forever,daemon=True).start();browser=p.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        try:
            page.goto(f'http://127.0.0.1:{srv.server_port}');page.wait_for_function('window.spring!==undefined',timeout=90000);meta=page.evaluate('spring.original');ver=browser.version
            for label,steps in [('rest60',[1/60]*72),('mixed',[1/30,1/120,0,1/60]*15),('repeat60',[1/60]*72)]:
                page.evaluate('spring.reset()');t=0.
                if label=='rest60':(out/'initial.json').write_text(json.dumps(page.evaluate('spring.detail()')))
                for i,dt in enumerate(steps):
                    t+=dt;snap=i in (0,len(steps)//2,len(steps)-1);v=page.evaluate('a=>spring.tick(...a)',[t,dt,snap]);pics=v.pop('images')
                    if label=='rest60' and i==0:(out/'first.json').write_text(json.dumps(page.evaluate('spring.detail()')))
                    if pics:
                        pics=[Image.open(io.BytesIO(base64.b64decode(x))).convert('RGB') for x in pics]
                        v['changedPixels']=[int(np.any(np.asarray(m)!=np.asarray(pics[0]),axis=2).sum()) for m in pics[1:]];images.append((label,i,pics))
                    v.update(sequence=label,frame=i);rows.append(v)
            rate=[page.evaluate('f=>spring.calendar(f)',f) for f in (30,60,120)]
            baseline=rate[1]['end']
            for entry in rate:
                entry['maxQComponentAgainst60Hz']=max(abs(x-y) for x,y in zip(entry.pop('end'),baseline))
                if entry['ticks']!=60 or not entry['frozen'] or entry['maxQComponentAgainst60Hz']>1e-10:raise AssertionError(('display-clock',entry))
            teleport=page.evaluate('spring.translated()');rejects=page.evaluate('spring.rejected()')
            if teleport['maxM']>1e-7 or teleport['maxQ']>1e-7 or not all(rejects):raise AssertionError(('teleport/unsupported',teleport,rejects))
        finally:
            if errors:print('browser errors',errors)
            browser.close();srv.shutdown()
    img=Image.new('RGB',(3*170,len(images)*222),'#24343e');ink=ImageDraw.Draw(img)
    for i,(name,frame,pics) in enumerate(images):
        for j,im in enumerate(pics):
            img.paste(im.resize((170,201),Image.Resampling.LANCZOS),(j*170,i*222));ink.text((j*170+2,i*222+202),f'{name} {frame} '+['official','independent','no colliders'][j],fill='white')
    img.save(out/'contacts.webp',lossless=True);report={'browser':ver,'sourceSHA':SHA,'meta':meta,'rows':rows,'displayClocks':rate,'teleport':teleport,'rejectedProfiles':rejects}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    if meta['owned']!=meta['official'] or max(v['candidate']['maxM'] for v in rows)>1e-7 or max(v['candidate']['maxQ'] for v in rows)>1e-7:raise AssertionError('official spring pose diverged')
    if any(v['changedPixels'][0]!=0 or v['changedPixels'][1]==0 for v in rows if 'changedPixels' in v):raise AssertionError('missing source equivalence or contact negative control')
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['asset','deps','chrome','out']:p.add_argument('--'+k,type=Path,required=True)
    r=run(**vars(p.parse_args()));print(r['meta'],r['rows'][-1]);print('max',max(x['candidate']['maxM'] for x in r['rows']))
