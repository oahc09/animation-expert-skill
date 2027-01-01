"""Offline origin, locked official Rive/WASM and signed-by-content pure state-machine fixtures."""
import argparse,hashlib,http.server,json,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def run(base,chrome,out):
 deps=base/'node_modules/@rive-app/canvas-advanced'
 if json.loads((deps/'package.json').read_bytes())['version']!='2.61.0':raise ValueError('pin official runtime 2.61.0')
 blobs={'transition':'58fbd621ccbcb7ef45b33ae10293643929257805','triggers':'42ec9641b11be4b8e20822796c73d06da2f39c75'}
 for k,v in blobs.items():
  b=(base/(k+'.riv')).read_bytes()
  if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=v:raise ValueError('unexpected source fixture '+k)
 files={'/driver.mjs':(ROOT/'adapters/web/rive-driver.mjs','text/javascript'),'/runtime.mjs':(deps/'canvas_advanced.mjs','text/javascript'),'/probe.mjs':(ROOT/'tools/rive-transition-page.mjs','text/javascript'),'/rive.wasm':(deps/'rive.wasm','application/wasm')}
 for k in blobs:files['/'+k+'.riv']=(base/(k+'.riv'),'application/octet-stream')
 class Handler(http.server.BaseHTTPRequestHandler):
  def do_GET(self):
   if self.path=='/':b=b'<!doctype html><title>Offline Rive animation test</title>';mime='text/html'
   elif self.path in files:path,mime=files[self.path];b=path.read_bytes()
   else:self.send_error(404);return
   self.send_response(200);self.send_header('Content-type',mime);self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def log_message(self,*_):pass
 with http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler) as s,sync_playwright() as p:
  threading.Thread(target=s.serve_forever,daemon=True).start();browser=p.chromium.launch(executable_path=str(chrome.resolve()),chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking']);page=browser.new_page()
  url='http://127.0.0.1:'+str(s.server_port);page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(url+'/') else route.abort())
  page.goto(url);rows={k:page.evaluate("async k=>await(await import('/probe.mjs')).capture(k)",k) for k in ('official','adapter','skip-all-zero')};version=browser.version;browser.close();s.shutdown()
 assert rows['official']==rows['adapter'],'fresh runtime equivalence failed'
 assert rows['official']['triggers']['rows'][1]['rgba']!=rows['skip-all-zero']['triggers']['rows'][1]['rgba'],'missing negative control'
 assert rows['official']['transition']['rows'][0]['meanLuma']==0 and rows['official']['transition']['rows'][3]['meanLuma']==255
 result={'runtimeVersion':'2.61.0','wasmSHA256':hashlib.sha256((deps/'rive.wasm').read_bytes()).hexdigest(),'chrome':version,'blob':blobs,'cases':rows}
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('base',type=Path);p.add_argument('--chrome',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=run(a.base,a.chrome,a.out)
 for k,v in r['cases']['official'].items():print(k,v['sm'],[(row['dt'],row['changed'],row['events'],row['diffPixels']) for row in v['rows']])
