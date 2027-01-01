"""Compare fixed Android SceneActivity checkpoints against host poses, never release goldens."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time
from PIL import Image, ImageChops, ImageStat

def require(value,message):
    if not value:
        raise RuntimeError(message)

def run(serial,out,cases):
    out.mkdir(exist_ok=True,parents=True)
    adb=['adb','-s',serial]
    def shell(*cmd):
        return subprocess.check_output(adb+['shell',*cmd],timeout=25,text=True).strip()
    def snapshot(name):
        deadline=time.monotonic()+6
        while True:
            view=read_view(name)
            if view is not None:
                view.save(out/(name+'.png'))
                return view
            require(time.monotonic()<deadline,'scene did not settle '+name)
            time.sleep(.25)
    def read_view(name):
        data=subprocess.check_output(adb+['exec-out','screencap','-p'],timeout=15)
        image=Image.open(io.BytesIO(data)).convert('RGB')
        w,h=image.size
        sw,sh={'A':(1264,2800),'C':(1200,800)}.get(name[0],(768,960))
        vw=min(w,h*sw//sh)
        vh=vw*sh//sw
        x,y=(w-vw)//2,(h-vh)//2
        view=image.crop((x,y,x+vw,y+vh))
        if view.getextrema()[0][1]-view.getextrema()[0][0]<=170:
            return None
        if name.startswith('C'):
            # The system splash can still be visible during the portrait to landscape transition.
            if w<h or ImageChops.difference(view.getchannel('R'),view.getchannel('G')).getextrema()[1]<65:
                return None
        return view
    app='org.animlab'
    activity=app+'/.SceneActivity'
    report=dict(command=sys.argv,device=shell('getprop','ro.product.model'),sdk=shell('getprop','ro.build.version.sdk'),
                emulator=shell('getprop','ro.kernel.qemu')=='1',checkpoints=[])
    def wait(pid,generation,tick,reuse=False):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            log=subprocess.check_output(adb+['logcat','-d','--pid='+pid,'-v','raw','-s','AnimScene:I'],text=True)
            if (f'draw generation={generation} tick={tick} ' in log and
                    (not reuse or f'reuse generation={generation} tick={tick} bytes=0' in log)):
                time.sleep(.35)
                return log
            time.sleep(.2)
        raise RuntimeError('draw timeout '+log[-500:])
    def check_lab(case,tick,option=''):
        name=f'{case}-{tick}'+('-'+option if option else '')
        start=['am','start','-S','-W','-n',activity,'--es','scene',case,'--ei','tick',str(tick)]
        if option=='rolling':
            start+=['--ez','rolling','true']
        elif option:
            start+=['--es','disable',option]
        shell(*start)
        pid=shell('pidof',app)
        require(pid,'activity not running')
        log=wait(pid,1,tick)
        (out/(name+'.log')).write_text(log,'utf8')
        image=snapshot(name)
        frames=json.loads(Path('fixtures/golden',case,'trace.json').read_text('utf8'))['frames']
        expected=frames[tick]
        line=next(line for line in log.splitlines() if line.startswith(f'{case} tick={tick} '))
        fields=dict(kv.split('=',1) for kv in line.split()[1:])
        row=dict(name=name,pixels=hashlib.sha256(image.tobytes()).hexdigest(),data=fields)
        if option in ('','rolling','compression'):
            with Image.open(Path('fixtures/golden',case,expected['image'])) as ref:
                size=(158,350) if case=='A' else (150,100)
                delta=ImageChops.difference(image.resize(size),ref.resize(size))
                row['thumbnailMeanAbs']=ImageStat.Stat(delta).mean
                require(max(row['thumbnailMeanAbs'])<8,'wrong scene or orientation '+name)
        if case=='A':
            require(int(fields['frame'])==expected['frame'],'frame '+name)
            require(fields['rolling']==str(option=='rolling').lower(),'cache mode')
            x,y=expected['keypoints']['comet']
            center=image.getpixel((round(x*image.width/1264),round(y*image.height/2800)))
            require(min(center)>=245,'comet center '+str(center))
        else:
            require(int(fields['baked'])==expected['baked'] and
                    int(fields['run'])==(expected['state']=='run'),'mode '+name)
            steps=sum(e.startswith('step:') for f in frames[:tick+1] for e in f['events'])
            require(int(fields['steps'])==steps,'step count')
            roots=[expected['roots'][k]['p'][0] for k in ('base.','long.')]
            if option=='root':
                roots=[0,0]
            require(math.dist(roots,list(map(float,fields['root'].split(','))))<=1e-5,'root motion')
            require(float(fields['gpuError'])<=1e-4,'GPU vertex')
            require((float(fields['slip'])>.01)==(option=='ik'),'foot pin')
        report['checkpoints'].append(row)
        print(name,line,flush=True)
        return image
    def sequence():
        shell('am','start','-S','-W','-n',activity,'--es','scene','A')
        log=wait(shell('pidof',app),2,48)
        (out/'A-live.log').write_text(log,'utf8')
        require('released generation=1' in log and 'A tick=48 frame=0 ' in log,'surface recreation')
        pairs=[(int(i),int(f)) for i,f in re.findall(r'A tick=(\d+) frame=(\d+)',log) if 24<=int(i)<=36]
        require(pairs==list(zip(range(24,37),[*range(24,12,-1),48])),'reverse or seek '+str(pairs))
        report['A-reverse']=pairs
        a=check_lab('A',36)
        b=check_lab('A',36,'rolling')
        diff=ImageChops.difference(a,b)
        error=max(high for low,high in diff.getextrema())
        report['A-mode-max-channel']=error
        require(error<=3,'A mode pixel delta '+str(error))
    def check(case,tick,hidden=False,reuse=False):
        name=f'{case}-{tick}'+('-hidden' if hidden else '')+('-reuse' if reuse else '')
        start=['am','start','-W','-n',activity,'--es','scene',case,'--ei','tick',str(tick)]
        if hidden:
            start+=['--ez','hideCrystal','true']
        if reuse:
            start+=['--ez','reuse','true']
        shell('am','force-stop',app)
        shell(*start)
        pid=shell('pidof',app)
        require(pid,'scene not running')
        log=wait(pid,1,tick,reuse)
        image=snapshot(name)
        expected=json.loads(Path('out/replay',case,'trace.json').read_text('utf8'))['frames'][tick]
        line=re.search(rf'^tick={tick} us=(\d+) frame=(\d+) tipL=([^,]+),([^ ]+) eye=(\d) mint=(\d) ',log,re.M)
        require(line,'missing packet '+name)
        require(line[1]==expected['logicalUs'] and int(line[5])==expected['eye'] and
                int(line[6])==int(expected['slots'][2]=='mint'),'time/slots '+name)
        if case=='D':
            require(int(line[2])==expected['frame'],'comet '+name)
        err=math.dist([float(line[3]),float(line[4])],expected['joints']['tipL']['p'][:2])
        require(err<=1e-5,'tip '+name)
        if name=='D-75':
            shell('am','send-trim-memory',app,'RUNNING_LOW')
            wait(pid,2,tick)
            require(snapshot('trim').tobytes()==image.tobytes(),'trim changed pixels')
            shell('input','keyevent','KEYCODE_HOME')
            time.sleep(.8)
            shell('am','start','-W','-n',activity)
            log=wait(pid,3,tick)
            require(log.count('2000000:blink')==1 and log.count('released generation=')==2,'events/releases')
            require(snapshot('resume').tobytes()==image.tobytes(),'resume changed pixels')
            report['recovery']='same pixels after trim and resume, blink delivered once'
        (out/(name+'.log')).write_text(log,'utf8')
        report['checkpoints'].append(dict(name=name,tipError=err,pixels=hashlib.sha256(image.tobytes()).hexdigest()))
        print(name,'tip error',err,flush=True)
        return image
    if cases in ('AC','all'):
        sequence()
        for tick in (0,30,60,120):
            check_lab('C',tick)
        for option in ('ik','compression','root'):
            check_lab('C',75,option)
        (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
        if cases=='AC':
            return
    check('B',90)
    check('B',165)
    frozen=check('D',45)
    require(check('D',60).tobytes()==frozen.tobytes(),'paused image changed')
    check('D',75)
    full=check('D',180)
    require(check('D',180,reuse=True).tobytes()==full.tobytes(),'batch reuse changed pixels')
    report['reuse']='same pixels after reusing 2D batch'
    hidden=check('D',180,True)
    diff=ImageChops.difference(full,hidden).getbbox()
    require(diff and diff[0]>.65*full.width and diff[3]<.55*full.height,'unexpected layer change')
    report['crystalDifferenceRect']=diff
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report['recovery'],diff)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--cases',choices=['BD','AC','all'],default='BD')
    parser.add_argument('--out',type=Path,default=Path('out/scene-smoke'))
    args=parser.parse_args()
    run(args.serial,args.out,args.cases)
