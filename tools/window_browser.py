"""Validate the shipped window lab with a sandboxed local Chrome, not Android WindowManager."""
import argparse,functools,http.server,io,json,threading
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from PIL import Image,ImageDraw
from tools.routing import ROOT
from tools.vector_browser import Quiet

def run(chrome,out):
    from playwright.sync_api import sync_playwright
    out=Path(out);out.mkdir(parents=True,exist_ok=True);bad=[];errors=[];shots=[]
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT))) as srv,sync_playwright() as pw:
        port=srv.server_address[1];th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        br=pw.chromium.launch(executable_path=str(Path(chrome).resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
        try:
            ctx=br.new_context(viewport=dict(width=800,height=700),device_scale_factor=1)
            def network(route):
                u=urlsplit(route.request.url)
                if u.scheme=='http' and u.hostname=='127.0.0.1' and u.port==port:route.continue_()
                else:bad.append(route.request.url);route.abort()
            ctx.route('**/*',network);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
            p.goto(f'http://127.0.0.1:{port}/adapters/web/window-lab.html');p.wait_for_function('typeof windowLab!=="undefined"')
            stale=p.evaluate("""()=>{const l=windowLab;l.init();l.draw(.5);l.ready();const old=l.epoch();l.resize(.5,205,286);const newOwner=l.draw(.5).owner;
             return {newOwner,oldCallbackAccepted:l.ready(old),newCallbackAccepted:l.ready(l.epoch())};}""")
            if stale!={'newOwner':'proxy','oldCallbackAccepted':False,'newCallbackAccepted':True}:raise AssertionError(('stale layout contents',stale))
            records=p.evaluate("""()=>{const l=windowLab,hist=[];
            const get=t=>{let f=l.draw(t),vis=[...document.querySelectorAll('.sheet')].filter(e=>getComputedStyle(e).display!=='none');
              if(vis.length!==1)throw Error('zero or two owners');let r=vis[0].getBoundingClientRect(),st=document.querySelector('#stage').getBoundingClientRect();
              const vals=[r.x-st.x,r.y-st.y,r.width,r.height],num=[f.rect.x,f.rect.y,f.rect.w,f.rect.h];return {f,geom:vals,err:Math.max(...num.map((x,i)=>Math.abs(x-vals[i])))};};
            for(let kind of ['icon','notification'])for(let [w,h] of [[230,340],[340,230]])for(let a of [0,.5,1])for(let t of [.1,.5,.9])for(let end of [true,false]){
              l.init(kind,w,h,a);let x=get(t);l.down(t,100);l.move(t,100+(end?13:-13));let y=get(t),after=t+.04,z=get(after);
              const err=Math.max(...y.geom.map((v,i)=>Math.abs(v-x.geom[i])));let v=Math.max(...x.f.values.map((r,i)=>Math.abs(r.v-y.f.values[i].v)));
              const ep=l.up(after,end),out=get(after),old=l.ready(ep-1),first=get(after+.016),ready=l.ready(ep),second=get(after+.032);
              if(x.f.owner!=='proxy'||old||first.f.owner!=='proxy'||ready!==end||second.f.owner!==(end?'window':'proxy'))throw Error('ownership');
              const terminal=l.done(after+.30,ep),twice=l.done(after+.30,ep);
              if(terminal!==(end?'complete':'cancel')||twice!==null||v>1e-7||err>.5)throw Error('terminal or continuity');
              hist.push({kind,w,h,a,t,end,jump:err,velocityJump:v,layoutErr:Math.max(x.err,y.err,z.err,first.err,second.err),owners:[first.f.owner,second.f.owner],terminal});}
              return hist;}""")
            if len(records)!=72 or max(r['layoutErr'] for r in records)>.5:raise AssertionError('geometry')
            stage=p.locator('#stage');snap=lambda:Image.open(io.BytesIO(stage.screenshot())).convert('RGB')
            for name in ('icon','notification'):
                p.evaluate("n=>{windowLab.init(n,260,315,.5);windowLab.draw(.5)}",name);before=snap()
                p.evaluate("()=>{windowLab.ready();windowLab.draw(.5)}");after=snap();diff=np.any(np.array(before)!=np.array(after),axis=2).sum()
                if diff:raise AssertionError(('real handoff changed pixels',name,int(diff)))
                box=stage.bounding_box();x=box['x']+130;y=box['y']+100;p.mouse.move(x,y);p.mouse.down();p.mouse.move(x-62,y,steps=4)
                p.evaluate("()=>windowLab.draw(.59)");drag=snap();p.mouse.up();p.evaluate("()=>windowLab.draw(.90)")
                cancel=snap();entries=p.evaluate('()=>windowLab.events()');pixels=int(np.any(np.array(after)!=np.array(drag),axis=2).sum())
                if pixels<500 or not any(e[0]=='move' for e in entries) or not any(e[0]=='cancel' for e in entries):raise AssertionError(('actual drag',name,pixels,entries))
                shots.extend([(name+' proxy',before),(name+' ready',after),(name+' drag',drag),(name+' cancelled',cancel)])
            board=Image.new('RGB',(4*260,2*344),'#132334');d=ImageDraw.Draw(board)
            for i,(label,pic) in enumerate(shots):x=i%4*260;y=i//4*344;board.paste(pic,(x,y));d.text((x+6,y+317),label,fill='white')
            board.save(out/'handoffs.webp',lossless=True)
            if bad or errors:raise AssertionError((bad,errors))
            report=dict(scope='actual Chrome software compositor, mouse input; not Android SystemUI or physical gesture/present',browser=br.version,runs=72,staleLayout=stale,
                maxHandoffPx=max(r['jump'] for r in records),maxPaintRectErrorPx=max(r['layoutErr'] for r in records),compositorProxyContentChangedPixels=[0,0],input='real pointer moves in both scenes',events=records,networkDenied=len(bad),pageErrors=errors)
            (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return {k:v for k,v in report.items() if k!='events'}
        finally:br.close();srv.shutdown();th.join(timeout=5)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--chrome',required=True);p.add_argument('--out',required=True);a=p.parse_args();print(json.dumps(run(a.chrome,a.out),indent=2))
