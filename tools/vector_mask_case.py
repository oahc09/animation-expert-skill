"""Independent expected premultiplied color/coverage for nested dynamic SVG masks. Actual pixels are Chromium."""
import argparse,base64,io,json,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from tools.routing import ROOT

def run(chrome,out):
    out=out.resolve();out.mkdir(parents=True,exist_ok=True)
    subprocess.run(['node',str(ROOT/'adapters/web/check-vector-masks.mjs'),str(out)],cwd=ROOT,check=True)
    source=json.loads((out/'inputs.json').read_text());results=[];shots=[];errs=[]
    with sync_playwright() as api:
        b=api.chromium.launch(executable_path=str(chrome.resolve()),chromium_sandbox=True,headless=True,args=['--disable-gpu','--disable-dev-shm-usage'])
        try:
            page=b.new_page();page.route('http**://**/*',lambda route:route.abort());page.on('pageerror',lambda e:errs.append(str(e)))
            for item in source['records']+[dict(t=0,mode='paint',**g) for g in source['gradients']]:
                mode,t=item['mode'],item['t'];svg=(out/(item['name']+'.svg')).read_text()
                data=page.evaluate("""async s=>{const i=new Image();i.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(s);await i.decode();const c=document.createElement('canvas');c.width=128;c.height=32;c.getContext('2d').drawImage(i,0,0);return c.toDataURL().split(',')[1]}""",svg)
                im=Image.open(io.BytesIO(base64.b64decode(data))).convert('RGBA');rgba=np.asarray(im).astype(float);x=np.arange(128)+.5;alpha=np.full(128,.8)
                if mode in ['alpha','both','reverse']:alpha*=.5*((x>=12*t)&(x<64+12*t))
                if mode in ['luma','both','reverse']:alpha*=(128/255)*.75*((x>=32)&(x<112))
                target=np.column_stack([alpha*j for j in [192,96,48,255]])[None,:,:]
                if mode=='paint':
                    y,xx=np.mgrid[:32,:128];phase=(xx+.5)/128 if item['kind']=='linear' else np.clip(np.hypot(xx+.5-64,y+.5-16)/64,0,1)
                    c=np.array([[int(col[i:i+2],16) for i in (1,3,5)]+[255] for off,col in item['stops']])
                    target=c[0]+(c[1]-c[0])*phase[:,:,None]
                premul=rgba.copy();premul[:,:,:3]*=rgba[:,:,3:]/255.
                err=np.max(abs(premul-target),axis=(0,1));mismatch=int(np.sum(np.any(abs(premul-target)>1.6,axis=2)))
                if mismatch:raise ValueError((item,err.tolist(),mismatch,rgba[16,45],target[0,45]))
                results.append(dict(**item,maxPremultipliedRGBAError=err.tolist(),mismatch=mismatch,visiblePixels=int((rgba[:,:,3]>0).sum())));shots.append(im)
            curved=json.loads((out/'curve.json').read_text())
            lengths=page.evaluate("""s=>[s.original,s.half].map(d=>{const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',d);return p.getTotalLength()})""",curved)
            relative=abs(lengths[1]/lengths[0]-.5)/.5
            if relative>.01:raise ValueError(('browser measured stroke >1% drift',lengths))
            version=b.version
        finally:b.close()
    if errs:raise ValueError(errs)
    board=Image.new('RGB',(5*144,4*57),'#213240');draw=ImageDraw.Draw(board)
    for i,(r,im) in enumerate(zip(results,shots)):
        x=i%5*144;y=i//5*57;board.paste(im,(x+3,y),im);draw.text((x+3,y+34),r['name'],fill='#f6ead6')
    board.save(out/'comparison.webp',lossless=True)
    result=dict(backend='Chrome '+version+' regular SVG image and canvas readback, software',browserCubicLengths=lengths,halfStrokeRelativeError=relative,rawFrames=results,fullyComparedPixels=128*32*len(results),premultipliedTolerance=1.6,geometry=source,scope='Original silent transparent card: black alpha, gray luminance in sRGB, moving boundaries, no masks and both layer orders. No hardware GPU coverage.')
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');print('frames',len(results),'pixel errors',sum(r['mismatch'] for r in results),'maxChannels',np.max([r['maxPremultipliedRGBAError'] for r in results],axis=0))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--chrome',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.chrome,a.out)
