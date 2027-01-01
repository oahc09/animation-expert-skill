"""Draw the native slot payload in real browser Canvas2D vs an independent Pillow source-order renderer.
Only the original named pixel-art display catalog is supported; no atlas rasterizer claim.
"""
import argparse,base64,io,json
from pathlib import Path
from urllib.parse import unquote
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
def run(oracle,comparison,art,chrome,out):
    source=json.loads(Path(oracle).read_text());case=json.loads(Path(comparison).read_text())['cases'];shapes=json.loads(Path(art).read_text())
    states=[r['slots'] for r in source['rows']]+[r[phase] for r in source['switches'] for phase in ['original','winter','back']]
    def ref(ids):
        image=Image.new('RGB',(72,64),'#c5d6d0');d=ImageDraw.Draw(image)
        for n in ids:
            for c,x,y,w,h in shapes[n]:d.rectangle((x,y,x+w-1,y+h-1),fill=c)
        return image
    def pixels(a,b):return int(np.any(np.array(a)!=np.array(b),axis=2).sum())
    rows=[];thumbs=[]
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=str(Path(chrome).resolve()),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
        try:
            page=b.new_page();page.set_content('<canvas width="72" height="64"></canvas>')
            for i,(native,s) in enumerate(zip(case,states)):
                names=[v['visible'] for v in s if v['visible'] is not None];gold=ref(names)
                raw=page.evaluate("""([draw,art])=>{const canvas=document.querySelector('canvas'),c=canvas.getContext('2d');c.fillStyle='#c5d6d0';c.fillRect(0,0,72,64);for(const item of draw){const name=decodeURIComponent(item.attachment.split('/').at(-1));for(const [color,x,y,w,h] of art[name]){c.fillStyle=color;c.fillRect(x,y,w,h);}}return canvas.toDataURL('image/png').split(',')[1]}""",[native['nativeDraw'],shapes])
                got=Image.open(io.BytesIO(base64.b64decode(raw))).convert('RGB');err=pixels(gold,got);neg=pixels(gold,ref(list(reversed(names))))
                if err:raise ValueError('source/native pixel mismatch '+str(i))
                rows.append(dict(i=i,kind=native['kind'],t=native['frame'],differentPixels=err,reversedOrderDifferences=neg))
                if i in [0,4,8,10,19,20,21,23,31]:thumbs.append((str(i)+': '+native['kind'],got))
            version=b.version
        finally:b.close()
    if len(rows)!=37 or max(r['reversedOrderDifferences'] for r in rows)<25:raise ValueError('draw-order negative control not sensitive')
    out=Path(out);out.mkdir(parents=True,exist_ok=True);sheet=Image.new('RGB',(3*144,3*150),'#263934');lab=ImageDraw.Draw(sheet)
    for k,(tag,img) in enumerate(thumbs):
        x=k%3*144;y=k//3*150;sheet.paste(img.resize((144,128),Image.Resampling.NEAREST),(x,y));lab.text((x+4,y+130),tag,'white')
    sheet.save(out/'slots.webp',lossless=True);(out/'pixels.json').write_text(json.dumps(dict(browser=version,count=len(rows),size=[72,64],scope='original pixel-art controls, source-model order on Pillow vs native SlotResolver.draw() output to Chromium Canvas2D, not DragonBones renderer or hardware',rows=rows),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();[p.add_argument('--'+k,required=True) for k in ['oracle','comparison','art','chrome','out']];run(**vars(p.parse_args()))
