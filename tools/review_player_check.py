"""Exercise the anonymous local-file player using real B pixels and TEST-ONLY curator/raters. No scores."""
import argparse,hashlib,json,zipfile
from io import BytesIO
from pathlib import Path
from PIL import Image
from tools.independent_review import visual

def run(chrome,source,revision,out):
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True,exist_ok=False)
    config=json.loads(source.read_bytes());config.update(rateBy=['synthetic-observer-a','synthetic-observer-b'],implementers=['synthetic-builder'])
    public=out/'public/visual.zip';key=out/'private/visual-key.json';visual(config,public,key,revision)
    with zipfile.ZipFile(public) as z:z.extractall(out/'viewer')
    with sync_playwright() as play:
        br=play.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
        try:
            ctx=br.new_context(viewport=dict(width=1000,height=1160),device_scale_factor=1)
            errors=[];network=[];page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda q:network.append(q.url.split(':',1)[0]))
            page.goto((out/'viewer/index.html').as_uri());page.wait_for_function("!document.getElementById('play').disabled")
            imgs={};target=10
            for side in 'AB':
                page.select_option('#side',side);page.wait_for_function("!document.getElementById('play').disabled")
                page.locator('#seek').focus();page.keyboard.press('Home')
                for i in range(target):page.keyboard.press('ArrowRight')
                loc=page.locator('#view img');loc.wait_for()
                assert page.locator('#seek').input_value()==str(target) and loc.get_attribute('src').endswith(f'/{side}/{target:04d}.png')
                png=loc.screenshot();im=Image.open(BytesIO(png)).convert('RGBA')
                path=out/'viewer'/loc.get_attribute('src');original=Image.open(path).convert('RGBA')
                if im.size!=original.size or im.tobytes()!=original.tobytes():
                    from PIL import ImageChops
                    im.save(out/'visible-mismatch.png');original.save(out/'expected-mismatch.png')
                    print('visible/expected',im.size,original.size,'differences',ImageChops.difference(im.convert('RGB'),original.convert('RGB')).getbbox(), 'computed',loc.evaluate('el=>[el.naturalWidth,el.naturalHeight,el.getBoundingClientRect().toJSON()]'),flush=True)
                    raise AssertionError('visible frame differs from original RGBA')
                imgs[side]=hashlib.sha256(im.tobytes()).hexdigest()
            assert imgs['A']!=imgs['B']
            page.click('#play');page.wait_for_function("document.getElementById('seek').value===document.getElementById('seek').max")
            assert not errors and set(network)=={'file'} and page.locator('#play').inner_text()=='Play'
            report=dict(candidate=revision,scope='local-file browser and TEST-ONLY viewer assignment, no actual independent human review',browser=br.version,framesPerSide=int(page.locator('#seek').input_value())+1,seekedFrame=target,nonFileRequests=0,eachVisibleFrameMatchesDecodedRawRGBA=True,differentSides=True,playbackReachedLastFrame=True,independentActualRatings=0)
            (out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
        finally:br.close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--chrome',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--revision',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.chrome,a.source,a.revision,a.out)
