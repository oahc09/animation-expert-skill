"""Render original silent vector fixtures through three pinned independent runtimes; no default remote asset fetches."""
import argparse,base64,contextlib,functools,http.server,io,json,threading
from urllib.parse import urlparse
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
from scipy import ndimage
from tools.routing import ROOT
from tools.vector_boolean_case import rect
from tools.vector_shapes import filled,boolean,repeat

def val(x):return {'a':0,'k':x}
def shape(v):return dict(ty='sh',ks=val(dict(i=[[0,0] for _ in v],o=[[0,0] for _ in v],v=v,c=True)))
def xf(layer=False):
    return dict(ty='tr',o=val(100),r=val(0),p=val([0,0,0]),a=val([0,0,0]),s=val([100,100,100]),sk=val(0),sa=val(0))
def project(feature):
    r=rect(12,14,80,85);hole=rect(35,37,25,32);b=rect(67,48,55,58)
    solid=dict(ty='fl',c=val([0.1,.7,.55,1]),o=val(100),r=2)
    group=[shape(r)]
    if feature=='holes':group+=[shape(hole[::-1])]
    if feature in ('subtract','reverse-subtract'):
        group=[*(shape(x) for x in ((r,b) if feature=='subtract' else (b,r))),dict(ty='mm',mm=3)]
    if feature in ('baked-subtract','baked-reverse'):
        operands=(r,b) if feature=='baked-subtract' else (b,r);group=[shape(x) for x in boolean([operands[0]],[operands[1]],'difference')]
    if feature in ('gradient','repeat'):
        if feature=='gradient':group+=[dict(ty='gf',t=1,o=val(100),r=1,s=val([12,20]),e=val([92,20]),g=dict(p=2,k=val([0,.9,.1,.2,1,.1,.3,.9])))]
        else:
            group=[shape(rect(14,45,22,22)),solid,dict(ty='rp',c=val(3.5),o=val(0),m=1,tr=dict(a=val([0,0]),p=val([31,0]),s=val([100,100]),r=val(0),so=val(100),eo=val(40)))]
    else:group.append(solid)
    if feature=='baked-repeat':
        group=[]
        for cp in repeat(filled([rect(14,45,22,22)]),3.5,0,[31,0],0,1,.4):
            tr=xf();tr['o']=val(cp['alpha']*100)
            group.append(dict(ty='gr',it=[*[shape(x) for x in cp['rings']],solid,tr]))
    group.append(xf());ks=xf(True);del ks['ty'];ks['p']=dict(a=1,k=[dict(t=0,s=[0,0,0],e=[10,0,0],i={'x':[.667],'y':[.667]},o={'x':[.333],'y':[.333]}),dict(t=10,s=[10,0,0])])
    return dict(v='5.12.2',fr=30,ip=0,op=30,w=160,h=130,nm='original-'+feature,ddd=0,assets=[],layers=[dict(ddd=0,ty=4,ind=1,nm=feature,sr=1,ks=ks,ao=0,ip=0,op=30,st=0,bm=0,shapes=[dict(ty='gr',it=group,nm='authored geometry')])])
def oracle(feat,frame):
    y,x=np.mgrid[:130,:160];x=x-frame+.5;y=y+.5
    box=lambda xx,yy,w,h:(x>=xx)&(x<xx+w)&(y>=yy)&(y<yy+h)
    a=box(12,14,80,85);b=box(67,48,55,58)
    if feat=='holes':return a&~box(35,37,25,32)
    if feat in ('subtract','baked-subtract'):return a&~b
    if feat in ('reverse-subtract','baked-reverse'):return b&~a
    if feat in ('repeat','baked-repeat'):return box(14,45,22,22)|box(45,45,22,22)|box(76,45,22,22)
    return a
def run(chrome,vendor,out):
    from tools.vector_browser import Quiet
    class Handler(Quiet):
        def translate_path(self,url):
            p=urlparse(url).path
            if p=='/players':return str(ROOT/'fixtures/vector-ops/players.html')
            if p.startswith('/vendor/'):
                x=(vendor/p[8:]).resolve()
                if x.is_relative_to(vendor):return str(x)
            return str(vendor/'NOT_FOUND')
    out.mkdir(parents=True,exist_ok=True);rows=[];shots=[];errors=[];denied=[]
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler) as srv,sync_playwright() as pw:
        th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();port=srv.server_address[1]
        b=pw.chromium.launch(executable_path=str(chrome.resolve()),headless=True,chromium_sandbox=True,args=['--disable-gpu','--disable-dev-shm-usage'])
        ctx=b.new_context(viewport={'width':640,'height':600},device_scale_factor=1)
        def route(r):
            u=urlparse(r.request.url)
            if u.scheme in ('blob','data') or (u.scheme=='http' and u.hostname=='127.0.0.1' and u.port==port):r.continue_()
            else:denied.append(r.request.url);r.abort()
        ctx.route('**/*',route);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)))
        try:
            p.goto(f'http://127.0.0.1:{port}/players');p.wait_for_function('window.ready === true',timeout=20000)
            for feat in ['solid','holes','gradient','repeat','baked-repeat','subtract','baked-subtract','reverse-subtract','baked-reverse']:
                source=project(feat);(out/(feat+'.json')).write_text(json.dumps(source,separators=(',',':'))+'\n')
                p.evaluate('d=>Promise.race([window.prepare(d),new Promise((_,n)=>setTimeout(()=>n(Error("load timeout")),15000))])',source)
                for frame in [0,10]:
                    data=p.evaluate('f=>window.setPose(f)',frame);im=[Image.open(io.BytesIO(base64.b64decode(a.split(',',1)[1]))).convert('RGBA') for a in data];arrays=[np.array(i) for i in im]
                    expected=oracle(feat,frame)
                    row=dict(feature=feat,frame=frame,players={})
                    for name,rgba in zip(['lottie-web-svg','dotlottie-web','skottie'],arrays):
                        mask=rgba[:,:,3]>30;row['players'][name]=dict(lit=int(mask.sum()),symmetricMaskDiff=int(np.sum(mask!=expected)),interiorRGBA=rgba[53,51+frame].tolist(),gradientRight=rgba[53,80+frame].tolist())
                    if frame==10:shots.append((feat,im))
                    rows.append(row)
            version=b.version
        finally:b.close();srv.shutdown();th.join()
    if errors or denied:raise ValueError([errors,denied])
    if any(min(v['lit'] for v in r['players'].values())<100 for r in rows if r['feature']=='solid'):raise ValueError('positive control blank')
    for row in rows:
        if row['feature'] in ('solid','holes','gradient','baked-repeat','baked-subtract','baked-reverse') and any(v['symmetricMaskDiff']!=0 for v in row['players'].values()):raise ValueError(('editable fallback changed mask',row))
        if row['feature']=='baked-repeat':
            for v in row['players'].values():
                if abs(v['interiorRGBA'][3]-255*(1-.6/3.5))>1 or abs(v['gradientRight'][3]-255*(1-1.2/3.5))>1:raise ValueError(('opacity fallback',row))
    board=Image.new('RGB',(3*164,len(shots)*151),'#23313e');d=ImageDraw.Draw(board)
    for j,(name,images) in enumerate(shots):
        for i,s in enumerate(images):
            x,y=i*164,j*151;board.paste(s,(x,y),s);d.text((x+3,y+132),['Lottie SVG','ThorVG path','Skottie'][i]+' '+name,fill='#f4eadd')
    board.save(out/'players.webp',lossless=True)
    result=dict(browser=version,packages={n:json.loads((vendor/n/'package.json').read_text())['version'] for n in ['lottie-web','@lottiefiles/dotlottie-web','canvaskit-wasm']},rows=rows,pageErrors=errors,denied=denied,scope='Silent, original shape JSON, two exact timeline states. Analytic inside-pixel oracle; differing operations and opacity/gradient pixels are recorded rather than assumed compatible.')
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');print([(r['feature'],r['frame'],[p['symmetricMaskDiff'] for p in r['players'].values()]) for r in rows])
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--chrome',type=Path,required=True);c.add_argument('--vendor',type=Path,required=True);c.add_argument('--out',type=Path,required=True);a=c.parse_args();run(a.chrome,a.vendor.resolve(),a.out)
