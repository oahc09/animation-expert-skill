"""Interactive test of the shipped editor over loopback only. The browser is not bundled."""
import argparse,contextlib,functools,http.server,io,json,threading,tempfile
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image,ImageDraw,ImageChops
from tools.routing import ROOT


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*_):pass


def run(chrome,out):
    from playwright.sync_api import sync_playwright
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if not (ROOT/'adapters/web/dist/vector-lab.js').is_file():raise ValueError('build adapters/web first')
    if not Path(chrome).is_file():raise ValueError('a local Chrome for Testing executable is required')
    events=[];errors=[];denied=[];shots={}
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT))) as srv, sync_playwright() as pw:
        th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        browser=pw.chromium.launch(executable_path=str(Path(chrome).resolve()),headless=True,chromium_sandbox=True,
                                   args=['--disable-dev-shm-usage','--disable-background-networking'])
        try:
            ctx=browser.new_context(viewport={'width':900,'height':820},device_scale_factor=1,accept_downloads=True)
            port=srv.server_address[1]
            def local_only(route):
                u=urlsplit(route.request.url)
                if u.scheme in ('blob','data') or (u.scheme=='http' and u.hostname=='127.0.0.1' and u.port==port):route.continue_()
                else:denied.append(route.request.url);route.abort()
            ctx.route('**/*',local_only);page=ctx.new_page();page.on('pageerror',lambda ex:errors.append(str(ex)))
            page.goto(f'http://127.0.0.1:{port}/adapters/web/vector-lab.html')
            status=page.locator('#status');svg=page.locator('#after svg');svg.wait_for()
            snap=lambda:Image.open(io.BytesIO(svg.screenshot())).convert('RGBA')
            base=snap();shots['Before']=base
            def drag(id,frac):
                node=page.locator('#'+id);box=node.bounding_box()
                current=float(node.input_value());lo=float(node.get_attribute('min'));hi=float(node.get_attribute('max'))
                x0=box['x']+8+(box['width']-16)*(current-lo)/(hi-lo);x1=box['x']+8+(box['width']-16)*frac
                y=box['y']+box['height']/2;page.mouse.move(x0,y);page.mouse.down();page.mouse.move(x1,y,steps=9);page.mouse.up()
                events.append([id,float(node.input_value()),status.inner_text()])
            drag('bend',.05);bend=snap();drag('mask',.25);edited=snap();shots['After two drags']=edited
            def changed(a,b):
                import numpy as np
                return int(np.any(np.asarray(a)!=np.asarray(b),axis=2).sum())
            changed_pixels=changed(base,edited)
            if not changed_pixels:raise AssertionError('actual drags did not alter rendered output')
            page.locator('#undo').click()
            if changed(snap(),bend):raise AssertionError('first undo did not restore prior pixels')
            page.locator('#undo').click()
            if changed(snap(),base):raise AssertionError('second undo did not restore original pixels')
            page.locator('#redo').click();page.locator('#redo').click()
            if changed(snap(),edited):raise AssertionError('redo pixel mismatch')
            with page.expect_download() as ready:page.locator('#save').click()
            with tempfile.TemporaryDirectory() as td:
                downloaded=Path(td)/'edited.json';ready.value.save_as(downloaded);document=json.loads(downloaded.read_bytes())
                if document.get('extra')!=json.loads((ROOT/'fixtures/vector/tidal-seal.json').read_bytes()).get('extra'):raise AssertionError('opaque extension lost')
                page.reload();page.locator('#after svg').wait_for();page.locator('#file').set_input_files(str(downloaded))
                page.wait_for_function('document.querySelector("#mv").textContent === String('+str(document['mask'])+')')
                restored=snap()
                if changed(restored,edited):
                    restored.save(out/'mismatched-import.png');edited.save(out/'mismatched-edited.png')
                    print(json.dumps({'reimportDiff':changed(restored,edited),'pageIds':page.locator('svg [id]').evaluate_all('(els)=>els.map(e=>e.id)')}))
                    raise AssertionError('file round-trip changed actual pixels')
                shots['Imported download']=restored
                # Invalid input must keep the last good project drawn and expose a reason.
                bad=Path(td)/'invalid.json';bad.write_text('{}');page.locator('#file').set_input_files(str(bad))
                page.wait_for_function('!document.querySelector("#status").textContent.startsWith("Revision")')
                if changed(snap(),edited):raise AssertionError('invalid upload replaced last good render')
            if errors or denied:raise AssertionError('unexpected browser/network activity: '+repr([errors,denied]))
            domids=page.locator('svg [id]').evaluate_all('(els)=>els.map(e=>e.id)')
            if len(domids)!=len(set(domids)):raise AssertionError('multiple SVGs share document IDs')
            result={'scope':'actual Chromium on original cloud; headless software, pointer input; not physical Android/touch',
                    'browser':browser.version,'viewport':[900,820],'dpr':1,'events':events,'changedPixels':changed_pixels,
                    'imageSize':base.size,'definitionIds':domids,'firstUndoDiff':0,'secondUndoDiff':0,'redoDiff':0,'reimportDiff':0,
                    'invalidKeptPrevious':True,'pageErrors':errors,'nonLoopbackRequests':len(denied)}
            board=Image.new('RGB',(len(shots)*300,332),'#132334');draw=ImageDraw.Draw(board)
            for i,(lb,im) in enumerate(shots.items()):
                bg=Image.new('RGBA',im.size,'#142837');bg.alpha_composite(im);bg.thumbnail((284,284))
                board.paste(bg.convert('RGB'),(300*i+(300-bg.width)//2,16));draw.text((300*i+20,305),lb,fill='#e4f2ef')
            board.save(out/'browser.png');(out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
        finally:
            browser.close();srv.shutdown();th.join(timeout=5)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--chrome',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    print(json.dumps(run(a.chrome,a.out),indent=2))
