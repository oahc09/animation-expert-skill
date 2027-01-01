"""G: real pointer + browser frame timestamps, shared DOM identity, 4-track cut and stale-owner denial."""
import argparse,functools,http.server,io,json,threading
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from PIL import Image,ImageDraw
from tools.routing import ROOT
from tools.vector_browser import Quiet
def run(chrome,out):
    from playwright.sync_api import sync_playwright
    out=Path(out);out.mkdir(parents=True,exist_ok=True);pics=[];rows=[];fault=[]
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT))) as srv,sync_playwright() as pw:
        port=srv.server_address[1];th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        br=pw.chromium.launch(executable_path=str(Path(chrome).resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
        try:
            c=br.new_context(viewport=dict(width=760,height=680),device_scale_factor=1);c.route('**/*',lambda r:r.continue_() if urlsplit(r.request.url).netloc==f'127.0.0.1:{port}' else r.abort())
            p=c.new_page();p.on('pageerror',lambda e:fault.append(str(e)));p.goto(f'http://127.0.0.1:{port}/adapters/web/shared-gesture.html');p.wait_for_function('!!window.sharedGesture')
            stage=p.locator('#stage');shot=lambda:Image.open(io.BytesIO(stage.screenshot())).convert('RGB').copy()
            p.evaluate('()=>{window.originalTile=document.querySelector("#shared");sharedGesture.reset();sharedGesture.paint(.60)}')
            pics.append(('Proxy at 60%',shot()))
            before=p.evaluate('()=>JSON.stringify(sharedGesture.snapshot().rect)');p.click('#ready');pics.append(('Transferred owner',shot()))
            assert p.evaluate('()=>document.querySelector("#content #shared")===originalTile && document.querySelectorAll("#shared").length===1')
            assert p.evaluate('()=>JSON.stringify(sharedGesture.snapshot().rect)')==before
            changed=int(np.count_nonzero(np.any(np.asarray(pics[0][1])!=np.asarray(pics[1][1]),axis=2)));assert changed==0,changed
            rows=p.evaluate("""()=>{let r=[];const l=sharedGesture;for(const cut of [.15,.48,.8])for(const end of [false,true]){l.reset();let a=l.paint(cut),old=l.epoch;l.retarget(cut,end?12:-12);let b=l.snapshot(),ep=l.end(cut+.04,end),stale=l.ready(old),ok=l.ready(ep);let first=l.finish(cut+.40,ep),twice=l.finish(cut+.40,ep);r.push({cut,end,stale,ok,first,twice,rectJump:Math.max(...a.values.map((v,i)=>Math.abs(v.x-b.values[i].x))),velocityJump:Math.max(...a.values.map((v,i)=>Math.abs(v.v-b.values[i].v))),radiusJump:Math.abs(a.radius-b.radius),radiusVelocityJump:Math.abs(a.radiusVelocity-b.radiusVelocity),progressJump:Math.abs(a.progress-b.progress),sameElement:document.querySelector('#shared')===originalTile})}return r}""")
            for r in rows:assert not r['stale'] and r['ok']==r['end'] and r['first']==('complete' if r['end'] else 'cancel') and r['twice'] is None and r['sameElement'] and max(r[k] for k in ('rectJump','velocityJump','radiusJump','radiusVelocityJump','progressJump'))<1e-8,r
            p.click('#launch');p.wait_for_function("sharedGesture.snapshot().progress>.18");box=stage.bounding_box();p.mouse.move(box['x']+230,box['y']+200);p.mouse.down();p.mouse.move(box['x']+145,box['y']+200,steps=4);p.mouse.move(box['x']+60,box['y']+200,steps=4);p.wait_for_timeout(165);pics.append(('Actual drag back',shot()));p.mouse.up();p.wait_for_function("sharedGesture.events().some(e=>e[0]==='terminal')");pics.append(('Return cancelled',shot()))
            live=p.evaluate("()=>({events:sharedGesture.events(),ticks:sharedGesture.frames(),end:sharedGesture.snapshot(),identity:document.querySelector('#shared')===originalTile})")
            kinds=[r[0] for r in live['events']];assert kinds.count('down')==1 and kinds.count('move')>=1 and kinds.count('return')==1 and live['events'][-1]==['terminal','cancel'] and live['identity'],live
            ticks=live['ticks'];assert len(ticks)>=5 and min(np.diff(ticks))>0 and not fault
            board=Image.new('RGB',(2*320,2*398),'#172833');draw=ImageDraw.Draw(board)
            for k,(label,pic) in enumerate(pics):x=(k%2)*320;y=(k//2)*398;board.paste(pic,(x,y+25));draw.text((x+5,y+4),label,fill='white')
            board.save(out/'handoff.webp',lossless=True)
            report=dict(scope='Chrome software compositor and actual Playwright mouse on shipped page, no Android/native finger/device presentation timestamps',browser=br.version,sameOwnerPixels=changed,cuts=rows,live=live,renderCallbackIntervalsMs=np.round(np.diff(ticks),3).tolist(),errors=fault)
            (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(len(rows),len(ticks),changed,kinds[-3:])
        finally:br.close();srv.shutdown();th.join(timeout=5)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--chrome',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.chrome,a.out)
