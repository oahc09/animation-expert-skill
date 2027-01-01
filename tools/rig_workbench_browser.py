"""Exercise ten shipped rig workspaces over loopback; host browser CPU evidence, not a physical display."""
import argparse,functools,http.server,io,json,threading,hashlib
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from tools.routing import ROOT
from tools.vector_browser import Quiet
def run(chrome,out):
 out=Path(out);out.mkdir(parents=True,exist_ok=True); rows={};errors=[];blocked=[];screens=[]
 source=ROOT/'fixtures/lab/lamb-rig.json';initial=source.read_bytes();digest=lambda b:hashlib.sha256(b).hexdigest()
 with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT))) as srv,sync_playwright() as p:
  thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start();port=srv.server_port
  b=p.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking']);ctx=b.new_context(viewport={'width':1080,'height':720},accept_downloads=True)
  def route(r):
   u=urlsplit(r.request.url)
   if u.scheme in ('blob','data') or (u.hostname=='127.0.0.1' and u.port==port):r.continue_()
   else:blocked.append(r.request.url);r.abort()
  ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(f'http://127.0.0.1:{port}/lab/');page.wait_for_function("document.querySelector('#status').textContent.includes('Revision')")
  def tab(n):page.locator('#nav button').nth(n).click()
  def values():return json.loads(page.locator('#result').inner_text())
  def snap(label):
   pic=Image.open(io.BytesIO(page.locator('#stage').screenshot())).convert('RGB');screens.append((label,pic));return np.array(pic)
  def export(id,path):
   with page.expect_download() as ev:page.locator('#'+id).click()
   ev.value.save_as(str(path));return path.read_bytes()
  def change(id,steps):
   el=page.locator('#'+id);el.focus()
   for _ in range(abs(steps)):el.press('ArrowRight' if steps>0 else 'ArrowLeft')
  try:
   rows['inspector']=values();tab(7);before=values()['keyCount'];page.locator('#optimize').click();rows['optimization']={'before':before,'after':values()['keyCount']};assert rows['optimization']=={'before':4,'after':3};page.locator('#undo').click()
   tab(5);orig=snap('Source pose');assert values()['changed']==0
   tab(2);change('pivotX',6);rows['bone']=values();tab(3);page.locator('#solve').click();page.wait_for_function("JSON.parse(document.querySelector('#result').textContent).proposal!==null");change('weight',-24);page.locator('#apply').click();rows['weights']=values();assert rows['weights']['proposal']['decision']=='rejected: stale revision';tab(1);change('angle',9);page.locator('#ease').click();rows['curve']=values()
   tab(4);rows['trajectory']=values();assert rows['trajectory']['length' if 'length' in rows['trajectory'] else 'pathLength']>0
   tab(5);rows['frameCompare']=values();edited=snap('Edit displacement');assert rows['frameCompare']['changed']>0
   tab(8);change('time',-140);rows['timeline']=values();assert rows['timeline']['timeUs']==360000;page.locator('#play').click();page.wait_for_function("JSON.parse(document.querySelector('#result').textContent).timeUs!==360000");page.locator('#play').click()
   page.locator('#audio').click();page.wait_for_function("JSON.parse(document.querySelector('#result').textContent).audioSync?.action==='reference started'");page.locator('#time').fill('905');page.locator('#sync').click();rows['webAudioClock']=values()['audioSync'];assert rows['webAudioClock']['action']=='seek' and abs(rows['webAudioClock']['driftUs'])>50000
   tab(6);page.locator('#profile').click();rows['cpuProfile']=values();assert rows['cpuProfile']['frames']==630
   tab(9);rows['formatLoss']=values();baked=json.loads(export('bake',out/'baked.json'));assert len(baked['frames'])==25 and 'editable skin weights' in baked['omitted']
   # Reimport the real downloaded bytes. Same ordinary preview mode/time is required for pixel equivalence.
   tab(8);page.locator('#time').fill('500');tab(0);gold=snap('Edited pose');raw=export('save',out/'edited.json');doc=json.loads(raw);assert doc['studioExtras']==json.loads(initial)['studioExtras']
   for i in range(4):page.locator('#undo').click()
   restored=snap('Undo');assert np.array_equal(restored,orig),int(np.any(restored!=orig,axis=2).sum())
   for i in range(4):page.locator('#redo').click()
   assert np.array_equal(snap('Redo'),gold) and export('save',out/'redone.json')==raw
   page.locator('#open').set_input_files(out/'edited.json');page.wait_for_function("document.querySelector('#status').textContent.includes('Revision 0')")
   assert np.array_equal(snap('Reimport'),gold) and export('save',out/'reimported.json')==raw
   unchanged=(source.read_bytes()==initial);assert unchanged and not errors and not blocked
   rows['roundTrip']={'sourceUnchanged':unchanged,'semanticSHA256':digest(raw),'expectedUndoEntries':4,'redoPixelDifferences':0,'reimportPixelDifferences':0,'originalToEditedPixels':int(np.any(gold!=orig,axis=2).sum()),'unknownFieldsUnchanged':True}
   assert rows['roundTrip']['originalToEditedPixels']>0
   rows['version']=b.version;rows['scope']='Desktop Chromium, software-backed Canvas2D and host mesh sampling. Not mobile touch, energy, human usability or GPU hardware.'
  finally:ctx.close();b.close();srv.shutdown();thread.join()
 board=Image.new('RGB',(750,2*210),'#17281e');draw=ImageDraw.Draw(board)
 for i,(label,pic) in enumerate(screens):
  x=(i%3)*250;y=(i//3)*210;board.paste(pic.resize((250,180)),(x,y+23));draw.text((x+8,y+4),label,fill='#dbe7b6')
 board.save(out/'workspaces.webp',lossless=True);(out/'report.json').write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--chrome',type=Path,required=True);a.add_argument('--out',type=Path,required=True);args=a.parse_args();run(args.chrome,args.out)
