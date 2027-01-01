"""Compare original DragonBones parser AND factory selection, then render real PNG regions through Chrome Canvas2D."""
import json,argparse,base64,io,functools,http.server,threading
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from tools.db_atlas import norm,Registry,read_region
from tools.make_wardrobe_atlas import source,ROOT
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def run(original,chrome,out):
    if out.exists():raise FileExistsError(out)
    out.mkdir(parents=True);base=ROOT/'fixtures/wardrobe/atlas';d=json.loads((base/'pages.json').read_bytes());obs=json.loads(original.read_bytes());srcart=json.loads((ROOT/'fixtures/wardrobe/pixel-art.json').read_bytes())
    reg=Registry();pages=[];entry={};imgs={}
    for spec,expected in zip(d['pages'],obs['pages'],strict=True):
        pg=norm(spec['data'],scale=spec['explicitScale']);pages.append(pg);img=Image.open(base/pg['imagePath']).convert('RGBA');imgs[pg['imagePath']]=img
        if {k:v for k,v in pg.items() if k!='duplicates'}!=expected:raise AssertionError('source atlas parse mismatch')
        reg.add(spec['bank'],pg,spec['fallback'])
    for (bank,k,auto),r in zip(d['queries'],obs['queries'],strict=True):
        v=reg.find(bank,k,auto)
        if [bank,k,auto,v[0]['imagePath'] if v else None]!=r:raise AssertionError(('factory lookup mismatch',bank,k,auto))
    for name in srcart:
        pg,region=reg.find('outfit',name);entry[name]={'page':pg['imagePath'],**region};rebuilt=read_region(imgs[pg['imagePath']],pg,region)
        if not np.array_equal(np.asarray(rebuilt),np.asarray(source(name,srcart))):raise AssertionError('incorrect crop, orientation, or overwritten page: '+name)
    def ref(names):
        im=Image.new('RGBA',(72,64),'#c5d6d0')
        for n in names:im.alpha_composite(source(n,srcart))
        return im
    folder=ROOT/'reports/v1.0.1/host/source-display-lists';cases=json.loads((folder/'comparison.json').read_bytes())['cases'];o=json.loads((folder/'oracle.json').read_bytes())
    official=[r['slots'] for r in o['rows']]+[r[p] for r in o['switches'] for p in ['original','winter','back']]
    result=[];thumbs=[];negs={}
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(base))) as srv,sync_playwright() as play:
        threading.Thread(target=srv.serve_forever,daemon=True).start();b=play.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking']);page=b.new_page()
        try:
            page.goto(f'http://127.0.0.1:{srv.server_port}/pages.json');page.set_content('<canvas width="72" height="64"></canvas>')
            script=(ROOT/'adapters/web/db-atlas.mjs').read_text();names=sorted(imgs)
            page.evaluate('async ({code,names})=>{window.atlasModule=await import(URL.createObjectURL(new Blob([code],{type:"text/javascript"})));window.imgs={};for(const n of names){const r=await fetch(n);if(!r.ok)throw Error(n);imgs[n]=await createImageBitmap(await r.blob());}}',{'code':script,'names':names})
            def draw(names,entries):
                raw=page.evaluate('({names,entries})=>{const c=document.querySelector("canvas"),g=c.getContext("2d");g.fillStyle="#c5d6d0";g.fillRect(0,0,72,64);for(const n of names)atlasModule.drawAtlasRegion(g,imgs,entries[n],0,0);return c.toDataURL().split(",")[1];}',dict(names=names,entries=entries));return Image.open(io.BytesIO(base64.b64decode(raw))).convert('RGBA')
            pix=lambda a,b:int(np.any(np.asarray(a)!=np.asarray(b),axis=2).sum())
            for i,(s,actual) in enumerate(zip(official,cases,strict=True)):
                sn=[z['visible'] for z in s if z['visible'] is not None];an=[z['attachment'].split('/')[-1] for z in actual['nativeDraw']]
                expected=ref(sn);render=draw(an,entry);err=pix(expected,render)
                if err:raise AssertionError(('source draw difference',i,err))
                result.append(dict(state=i,drawn=len(an),differentPixels=err))
                if i in [0,8,12,19,20,21]:thumbs.append((i,render))
            for n,change in [('short','trim'),('hood','rotation'),('wool','wrongPage')]:
                bad=dict(entry);v=dict(entry[n]);bad[n]=v
                if change=='trim':v['frame']=None
                elif change=='rotation':v['rotated']=not v['rotated']
                else:
                    pg=pages[1];bad[n]={'page':pg['imagePath'],**pg['textures']['wool']}
                mismatch=pix(ref([n]),draw([n],bad))
                if not mismatch:raise AssertionError('insensitive negative '+change)
                negs[change]=mismatch
            missing=page.evaluate('entry=>{try{atlasModule.drawAtlasRegion(document.querySelector("canvas").getContext("2d"),{},entry,0,0);return false;}catch(e){return String(e.message);}}',entry['wool'])
            if not missing or 'not loaded' not in missing:raise AssertionError('missing declared page not refused')
            transaction=page.evaluate('''(e)=>{
              const canvas=document.querySelector("canvas"),paint=slots=>atlasModule.wardrobeFrame(canvas,imgs,slots,"#c5d6d0");
              paint([e.wool,e.short]);const before=canvas.toDataURL();let error;
              try{paint([e.hood,{...e.long,page:"not-loaded.png"}]);}catch(ex){error=ex.message;}
              const preserved=before===canvas.toDataURL();paint([e.hood,e.long]);return {error,preserved,recovered:before!==canvas.toDataURL()};
            }''',entry)
            if not transaction['preserved'] or not transaction['recovered'] or 'not loaded' not in transaction['error']:raise AssertionError('partial skin swap')
            version=b.version
        finally:b.close();srv.shutdown()
    sheet=Image.new('RGB',(432,296),'#203133');g=ImageDraw.Draw(sheet)
    for j,(i,img) in enumerate(thumbs):
        x=j%3*144;y=j//3*148;sheet.paste(img.resize((144,128),Image.Resampling.NEAREST),(x,y));g.text((x+2,y+130),'state '+str(i),'white')
    sheet.save(out/'wardrobe.webp',lossless=True)
    result=dict(source=obs['source'],browser=version,pages=len(pages),queryCount=len(obs['queries']),authoredRegions=len(srcart),differentPixels=sum(x['differentPixels'] for x in result),states=result,negativePixels=negs,lateMissingTransaction=transaction,missingPage=missing,duplicates=[x['duplicates'] for x in pages],scope='Original parser/factory and previously source-verified draw order; actual Chromium Canvas2D against independent untrimmed authored art. Not DragonBones GPU or physical devices.')
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--chrome',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=run(a.source,a.chrome,a.out);print(r['queryCount'],len(r['states']),r['differentPixels'],r['negativePixels'])
