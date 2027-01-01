"""Compare true browser drag/scrub with C++ PathSampler, independent arc integrals, and pinned DB path source."""
import argparse,functools,http.server,io,json,math,subprocess,tempfile,threading
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
from PIL import Image,ImageDraw
from scipy.integrate import quad
from scipy.optimize import brentq,minimize_scalar
from playwright.sync_api import sync_playwright
from tools.vector_browser import Quiet
from tools.db_path_profile import SourceOpenPath
ROOT=Path(__file__).resolve().parents[1]
def bez(p,t):
    q=1-t
    return q**3*p[0]+3*t*q*q*p[1]+3*q*t*t*p[2]+t**3*p[3]
def der(p,t):
    a,b,c=np.diff(p,axis=0);return 3*((1-t)**2*a+2*(1-t)*t*b+t*t*c)
def ground(points,f):
    ps=[np.array(points[i:i+4],float) for i in range(0,len(points)-1,3)]
    def length(p,t):return quad(lambda u:float(np.linalg.norm(der(p,u))),0,t,epsabs=2e-10)[0]
    lengths=np.array([length(p,1) for p in ps]);d=np.clip(f,0,1)*lengths.sum()
    i=min(len(ps)-1,int(np.searchsorted(np.cumsum(lengths),d,side='right')));p=ps[i];d-=sum(lengths[:i])
    t=0. if d<1e-9 else 1. if d>=lengths[i]-1e-9 else brentq(lambda u:length(p,u)-d,0.,1.)
    return bez(p,t),der(p,t)/np.linalg.norm(der(p,t)),float(lengths.sum())
def native(exe,pts,fs):
    with tempfile.TemporaryDirectory() as td:
        f=Path(td)/'path.json';f.write_text(json.dumps(dict(points=pts,fractions=fs)));return json.loads(subprocess.check_output([str(exe),str(f)]))
def compare_source(core,out):
    src=out/'official.json';subprocess.run(['node',str(ROOT/'tools/dragonbones-path-oracle.mjs'),str(core),str(src)],timeout=30,check=True)
    data=json.loads(src.read_bytes());rows=[]
    for block in data['summary']:
        p=np.array(data['ctrl'][1:5],float)+block['shift'];items=[]
        display=dict(type='path',vertices=np.array(data['ctrl']).flatten().tolist(),lengths=[128],constantSpeed=block['constantSpeed'],weights=[1])
        source_profile=SourceOpenPath(display,resolved=np.asarray(block['world']).reshape(-1,2).tolist()) if block['weighted'] else None
        for f,x,y,a in block['rows']:
            if x is None or y is None or a is None:continue
            exact,td,_=ground(p,f);param=bez(p,f);tdp=der(p,f);tdp/=np.linalg.norm(tdp)
            tdir=td if block['constantSpeed'] else tdp
            err=math.degrees(math.acos(float(np.clip(np.dot(tdir,[math.cos(a),math.sin(a)]),-1,1))))
            items.append(dict(f=f,independentSourceProfileErr=float(np.linalg.norm(np.array(source_profile.sample(f))-[x,y])),exactArcPositionErr=float(np.linalg.norm(exact-[x,y])),directParameterErr=float(np.linalg.norm(param-[x,y])),directionErrDeg=err))
        rows.append(dict(shift=block['shift'],constantSpeed=block['constantSpeed'],weighted=block['weighted'],finite=len(items),count=len(block['rows']),
            missingWorldScalars=sum(v is None for v in block['world']),rows=items))
    if any(r['finite']!=(19 if r['weighted'] else 0)for r in rows):raise AssertionError('changed pinned source classification')
    if not all(max(x['directParameterErr'] for x in r['rows'])<1e-10 for r in rows if r['weighted'] and not r['constantSpeed']):raise AssertionError('source nonconstant speed no longer coincides with original cubic')
    if max(x['independentSourceProfileErr'] for r in rows for x in r['rows'])>1e-5:raise AssertionError('independent source position profile')
    return rows


def arc_profile(exe,core_output,out):
    # Infer t from world point, then integrate the true cubic speed between the recovered parameters.
    raw=json.loads(core_output.read_bytes());p=np.asarray(raw['ctrl'][1:5],float);fs=np.arange(1,20,dtype=float)/20
    vals=native(exe,p.tolist(),fs.tolist())['rows'];trueLen=ground(p,.5)[2];grid={}
    methods={'native-adaptive':[r['point']for r in vals]}
    for r in raw['summary']:
        if r['weighted'] and r['shift']==[0,0]:methods['source-constant' if r['constantSpeed'] else 'source-authored']=[v[1:3]for v in r['rows']]
    for name,points in methods.items():
        ts=[0.];errs=[]
        for xy in points:
            fit=minimize_scalar(lambda t:float(np.sum((bez(p,t)-xy)**2)),bounds=(ts[-1],1),method='bounded',options={'xatol':1e-13})
            if np.linalg.norm(bez(p,fit.x)-xy)>.00001: raise ValueError('sample is not on authored curve')
            ts.append(fit.x)
        ts.append(1.)
        for a,b in zip(ts,ts[1:]):errs.append(quad(lambda t:float(np.linalg.norm(der(p,t))),a,b,epsabs=2e-10)[0]/(trueLen/20)-1)
        grid[name]=dict(relativeStepErrors=errs,maxAbsError=max(abs(x)for x in errs))
    if grid['native-adaptive']['maxAbsError']>=.01:raise AssertionError('1% geometric arc-step budget')
    pic=Image.new('RGB',(600,260),'#162831');pen=ImageDraw.Draw(pic);colors=['#7de2c1','#ea936b','#dec875']
    lim=max(v['maxAbsError']for v in grid.values());pen.line((30,96,575,96),fill='#78929a')
    for j,(name,v) in enumerate(grid.items()):
        pen.line([(30+i*28,96-e/lim*64)for i,e in enumerate(v['relativeStepErrors'])],fill=colors[j],width=2)
        pen.text((32,176+j*22),f"{name}: maximum {v['maxAbsError']*100:.4f}% ",fill=colors[j])
    pen.text((30,3),'Signed relative arc step error / 20 equal input intervals',fill='white');pic.save(out/'arc-error.webp',lossless=True)
    return grid

def run(chrome,exe,core,out):
    out.mkdir(parents=True,exist_ok=True);source=compare_source(core,out);allrows=[];screens=[];errors=[];blocked=[]
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT))) as srv,sync_playwright() as pw:
        th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        b=pw.chromium.launch(executable_path=str(chrome),headless=True,chromium_sandbox=True,args=['--disable-dev-shm-usage','--disable-background-networking'])
        try:
            port=srv.server_port;ctx=b.new_context(viewport={'width':900,'height':720},device_scale_factor=1)
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname=='127.0.0.1' and u.port==port:r.continue_()
                else:blocked.append(r.request.url);r.abort()
            ctx.route('**/*',route);pg=ctx.new_page();pg.on('pageerror',lambda e:errors.append(str(e)));pg.goto(f'http://127.0.0.1:{port}/lab/path.html');can=pg.locator('#stage')
            pg.wait_for_function("document.querySelector('#stage').dataset.state")
            def state():return json.loads(can.get_attribute('data-state'))
            def snap(title):
                im=Image.open(io.BytesIO(can.screenshot())).convert('RGB');screens.append((title,im.copy()));return np.array(im)
            def score(mode,phase):
                initial=state();rows=[]
                for f in (0,.13,.43,.77,1):
                    s=pg.locator('#travel');s.focus();s.press('Home')
                    for _ in range(int(f*100)//10):s.press('PageUp')
                    # Browser may advance PageUp differently by platform: use Home plus arrows if necessary.
                    if int(s.input_value())!=int(f*100):
                        s.press('Home')
                        for _ in range(int(f*100)):s.press('ArrowRight')
                    a=state();assert a['f']==f and a['generation']==initial['generation']
                    n=native(exe,a['ctrl'],[f]);gt,t,sl=ground(a['ctrl'],f);pt=np.array(a['pt']);ct=np.array(n['rows'][0]['point'])
                    rows.append(dict(f=f,point=a['pt'],nativePoint=n['rows'][0]['point'],oraclePoint=gt.tolist(),browserVsNative=float(np.linalg.norm(pt-ct)),independentPositionPx=float(np.linalg.norm(pt-gt)),nativeLengthError=abs(n['length']-sl),length=a['length'],tangentDot=float(np.dot(t,a['tangent']))))
                assert max(r['browserVsNative']for r in rows)<1e-8 and max(r['independentPositionPx']for r in rows)<.02 and min(r['tangentDot']for r in rows)>.9999
                allrows.append(dict(id=mode,phase=phase,controls=a['ctrl'],generation=a['generation'],rows=rows));return a
            for mode in ('scarf','tail'):
                pg.locator('#'+mode).click();st=score(mode,'original');orig=snap(mode+' / rest')
                box=can.bounding_box();x,y=st['ctrl'][2];start=[box['x']+x/640*box['width'],box['y']+y/360*box['height']]
                pg.mouse.move(*start);pg.mouse.down();pg.mouse.move(start[0]+25,start[1]-45,steps=7);pg.mouse.up();ch=score(mode,'dragged');after=snap(mode+' / dragged')
                assert ch['generation']>st['generation'] and ch['ctrl']!=st['ctrl'];diff=int(np.count_nonzero(np.any(orig!=after,axis=2)));assert diff>600;allrows[-1]['changedPixels']=diff
                pg.locator('#reset').click();reset=state();assert reset['ctrl']==st['ctrl'];im=np.array(Image.open(io.BytesIO(can.screenshot())).convert('RGB'));assert np.array_equal(im,orig)
            version=b.version
        finally:b.close();srv.shutdown();th.join()
    assert not errors and not blocked
    sheet=Image.new('RGB',(720,2*222),'#172932');d=ImageDraw.Draw(sheet)
    for i,(t,im) in enumerate(screens):
        im.thumbnail((356,192));x=i%2*360;y=i//2*222;sheet.paste(im,(x,y));d.text((x+6,y+197),t,fill='white')
    sheet.save(out/'accessories.webp',lossless=True)
    report=dict(browser=version,arcSteps=arc_profile(exe,out/'official.json',out),scope='original CPU/Web canvas host; true source weighted/unweighted profile is separate from native high-accuracy mode. No physical/Spine runtime claim.',source=source,interactive=allrows,unexpectedRequests=blocked,errors=errors);(out/'comparison.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('chrome','native','core','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();run(a.chrome.resolve(),a.native.resolve(),a.core.resolve(),a.out)
