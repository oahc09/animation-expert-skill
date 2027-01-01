"""Execute a licensed, unmodified external character in official three-vrm and compare an independent morph-only profile."""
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
    out.mkdir(parents=True);mapping={'/source.vrm':(asset,'application/octet-stream'),'/face-runtime.js':(ROOT/'adapters/web/dist/face.js','text/javascript'),'/page.mjs':(ROOT/'tools/vrm-face-page.mjs','text/javascript'),'/face.mjs':(ROOT/'adapters/web/vrm-face.mjs','text/javascript')}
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
    rows=[];tiles=[];cases=[('neutral',{},0,0),('open vowel',{'aa':1},0,0),('surprised',{'surprised':1},0,0),('speak and look',{'ou':.9,'aa':.3},65,-19),('L wink',{'blinkLeft':1},0,0),('R wink',{'blinkRight':1},0,0),('shut',{'blink':1},0,0),('happy+blink',{'happy':.72,'blink':1,'aa':.8},0,0),('sad+vowel',{'sad':.72,'ih':.75,'blinkRight':.4},0,0),('blended',{'happy':.65,'surprised':.63,'ou':.85,'blink':1},0,0),('gaze left',{},-75,25),('gaze right',{},150,-140),('reset',{},0,0)]
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Serve) as srv,sync_playwright() as p:
        threading.Thread(target=srv.serve_forever,daemon=True).start();browser=p.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('console',lambda m:errors.append(m.text[:500]) if m.type=='error' else None)
        try:
            page.goto(f'http://127.0.0.1:{srv.server_port}');page.wait_for_function('window.testFace!==undefined',timeout=90000)
            summary=page.evaluate('testFace.summary')
            def calc(args):
                data=page.evaluate('a=>testFace.frame(...a)',args);im=Image.open(io.BytesIO(base64.b64decode(data.pop('image')))).convert('RGB');return data,im
            def diff(a,b):return int(np.any(np.asarray(a)!=np.asarray(b),axis=2).sum())
            mapped={}
            for label,scores,mirror,preview in [('host L',{'blinkLeft':1},False,False),('host preview mirror',{'blinkLeft':1},False,True),('host input mirror',{'blinkLeft':1,'gazeX':.6},True,False),('host speak',{'viseme':.8,'jaw':.3,'smile':.25},False,False)]:
                data=page.evaluate('f=>testFace.map(f)',dict(actor='host',seconds=1,scores=scores,inputMirrored=mirror,previewMirrored=preview));mapped[label]=data
                cases.append((label,data['input'],data['yaw'],data['pitch']))
            if mapped['host L']!=mapped['host preview mirror'] or mapped['host input mirror']['input']['blinkRight']!=1 or mapped['host input mirror']['yaw']>=0:raise AssertionError(mapped)
            pairs=[]
            for label,channels,yaw,pitch in cases:
                ref,img=calc([channels,'official',yaw,pitch]);own,candidate=calc([channels,'own',yaw,pitch]);na,naive=calc([channels,'naive',yaw,pitch])
                error=max(abs(x-y) for k in ref['weights'] for x,y in zip(ref['weights'][k],own['weights'][k]));pix=diff(img,candidate)
                qerr=max(min(max(abs(z-h) for z,h in zip(q,own['eyeRaw'][k])),max(abs(z+h) for z,h in zip(q,own['eyeRaw'][k]))) for k,q in ref['eyeRaw'].items())
                if own['vertexCount']<1 or own['maxVertexError']>1e-6 or error>1e-8 or qerr>1e-7 or max(ref['eyeError'].values())>1e-5 or pix or ref['calls']<1:raise AssertionError((label,error,pix,qerr))
                if (label in ('happy+blink','sad+vowel','blended','gaze left','gaze right') and diff(naive,img)==0) or (label=='reset' and diff(img,neutral)):raise AssertionError(('missing control',label))
                if label in ('happy+blink','sad+vowel','gaze right'):pairs.append((label,img,naive,candidate))
                if not tiles:neutral=img
                rows.append(dict(case=label,inputs=channels,yaw=yaw,pitch=pitch,officialWeightMaxError=error,correctedDifferentPixels=pix,naiveDifferentPixels=diff(naive,img),changedFromNeutral=diff(img,neutral),rawEyeMaxComponentError=qerr,eyeAngleErrorDegrees=ref['eyeError'],drawCalls=ref['calls'],vertices=own['vertexCount'],worldVertexMaxError=own['maxVertexError'],visibleContribution=ref['contribution'],lipSeamVerticalGapMetres=own['lipSeam'],worldBounds=ref['bounds'],groups=own['groups']))
                tiles.append((label,img))
            byname={r['case']:r for r in rows};iris=lambda n:byname[n]['visibleContribution']['EyeIris'];mouth=lambda n:sum(byname[n]['visibleContribution']['FaceMouth'].values())
            if iris('L wink')!={'viewerLeft':iris('neutral')['viewerLeft'],'viewerRight':0} or iris('R wink')!={'viewerLeft':0,'viewerRight':iris('neutral')['viewerRight']} or any(iris('shut').values()) or not mouth('open vowel')>mouth('neutral')>0:raise AssertionError('authored eye/mouth surface ablation failed')
            for a,b in zip(byname['neutral']['lipSeamVerticalGapMetres'],byname['open vowel']['lipSeamVerticalGapMetres']):
                if not b>a>0:raise AssertionError('selected lip seam did not open')
            ver=browser.version
        finally:
            if errors:print('browser errors:',errors[-6:],flush=True)
            browser.close();srv.shutdown()
    sheet=Image.new('RGB',(4*180,((len(tiles)+3)//4)*180),'#21313e');d=ImageDraw.Draw(sheet)
    for i,(label,im) in enumerate(tiles):
        x=i%4*180;y=i//4*180;sheet.paste(im.resize((180,160),Image.Resampling.LANCZOS),(x,y));d.text((x+4,y+163),label,fill='white')
    side=Image.new('RGB',(3*216,len(pairs)*216),'#21313e');ink=ImageDraw.Draw(side)
    for i,(name,orig,wrong,correct) in enumerate(pairs):
        for j,(kind,im) in enumerate([('official',orig),('no override / no gaze',wrong),('independent',correct)]):
            side.paste(im.resize((216,192),Image.Resampling.LANCZOS),(216*j,216*i));ink.text((216*j+3,216*i+194),name+' / '+kind,fill='white')
    side.save(out/'ablation.webp',lossless=True)
    sheet.save(out/'face.webp',lossless=True);report=dict(assetSHA256=SHA,assetVersion='VRM 1.0.1; (c) 2022 pixiv Inc.; VRM Public License 1.0; model not redistributed',browser=ver,official='@pixiv/three-vrm@3.7.0 + three@0.186.0',summary=summary,rows=rows);(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['asset','deps','chrome','out']:p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();r=run(a.asset,a.deps,a.chrome,a.out);print([(v['case'],v['naiveDifferentPixels'],v['changedFromNeutral'],v['eyeAngleErrorDegrees']) for v in r['rows']])
