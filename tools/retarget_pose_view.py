"""Render unmodified Quaternius clip source and the independently retargeted VRM pose using Three.js loaders."""
import argparse,json,hashlib,base64,io,threading,http.server
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from tools.retarget_library import SRC_SHA,DST_SHA
ROOT=Path(__file__).resolve().parents[1]
def run(source,target,poses,deps,chrome,out):
    for p,sha in [(source,SRC_SHA),(target,DST_SHA)]:
        if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise ValueError('unexpected source model')
    for mod,ver in [('three','0.186.0'),('@pixiv/three-vrm','3.7.0')]:
        if json.loads((deps/mod/'package.json').read_bytes())['version']!=ver:raise ValueError('unpinned renderer')
    if out.exists():raise FileExistsError(out)
    out.mkdir(parents=True)
    mapping={'/source.glb':(source,'application/octet-stream'),'/source.vrm':(target,'application/octet-stream'),'/poses.json':(poses/'poses.json','application/json'),'/retrieval.json':(poses/'retrieval.json','application/json'),'/page.mjs':(ROOT/'tools/retarget-pose-page.mjs','text/javascript')}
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
    q=json.loads((poses/'poses.json').read_bytes());matched=[r for r in json.loads((poses/'retrieval.json').read_bytes())['rows'] if 'selectedWorld' in r];rows=[]
    def sheet(count,ncol):return Image.new('RGB',(180*ncol,229*count),'#21313e')
    def add(im,i,j,pic,label):
        tile=pic.resize((180,202),Image.Resampling.LANCZOS);im.paste(tile,(180*j,229*i));ImageDraw.Draw(im).text((180*j+3,229*i+204),label,fill='white')
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Serve) as srv,sync_playwright() as pw:
        threading.Thread(target=srv.serve_forever,daemon=True).start();browser=pw.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        try:
            page.goto(f'http://127.0.0.1:{srv.server_port}');page.wait_for_function('window.gait!==undefined',timeout=90000)
            def get(fn,i,kind):
                v=page.evaluate('a=>gait[a[0]](a[1],a[2])',[fn,i,kind]);im=Image.open(io.BytesIO(base64.b64decode(v.pop('png')))).convert('RGB')
                if v['triangles']<100 or v.get('error',0)>1e-5:raise AssertionError((fn,i,kind,v))
                return im,v
            cmp=sheet(len(q),5);verify=sheet(len(matched),4);previous=None;previousName=None
            for i,f in enumerate(q):
                ims=[];info=[]
                for j,k in enumerate(['source','naive','mapped','contact','warp']):
                    a,b=get('run',i,k);ims.append(np.asarray(a,dtype=int));info.append(b);add(cmp,i,j,a,f['clip'][:10]+' '+str(f['frame'])+' '+k)
                diff=lambda x,y:int(np.any(ims[x]!=ims[y],axis=2).sum())
                if diff(1,2)<50:raise AssertionError(('missing negative control',i))
                rows.append(dict(clip=f['clip'],frame=f['frame'],naiveVsMappedPixels=diff(1,2),mappedVsContactPixels=diff(2,3),lockedVsWarpPixels=diff(3,4),info=info))
            for i,row in enumerate(matched):
                for j,k in enumerate(['held','selected','transferred']):
                    pic,info=get('match',i,k);add(verify,i,j,pic,[row['query'],row['source'],('VRM - '+row['playback']['decision'].split('_')[0])][j])
                    if j==2:row['browserWorldErrorM']=info['error'];preview=pic
                result=page.evaluate('i=>gait.guarded(i)',i);shown=Image.open(io.BytesIO(base64.b64decode(result.pop('png')))).convert('RGB')
                accept=row['playback']['decision']=='PLAY'
                expected=preview if accept else previous
                if expected is None or np.any(np.asarray(shown)!=np.asarray(expected)) or result['appliedQuery']!=(row['query'] if accept else previousName):raise AssertionError(('guarded output changed unexpectedly',row['query'],result))
                previous=shown;previousName=result['appliedQuery'];row['actuallyPlayedQuery']=previousName
                add(verify,i,3,shown,'played: '+previousName)
            ver=browser.version
        finally:
            if errors:print('page errors',errors,flush=True)
            browser.close();srv.shutdown()
    cmp.save(out/'retarget.webp',lossless=True);verify.save(out/'selected.webp',lossless=True)
    result=dict(browser=ver,method='official source animation mixer + actual independently retargeted raw VRM nodes; WebGL SwiftShader',rows=rows,retrieved=[{k:r[k] for k in ['query','frame','source','sourceFrame','playback','actuallyPlayedQuery','distance','browserWorldErrorM','rootRelativeMeanJointGapM','rootRelativePeakJointGapM']} for r in matched])
    (out/'browser.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('source','target','poses','deps','chrome','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();print(run(**vars(a))['retrieved'])
