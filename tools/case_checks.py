"""Check hand-derived case invariants. This does not produce golden images."""
import json
import math
from pathlib import Path
import hashlib
from PIL import Image

from tools.replay import simulate,checksum


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def inspect(base,video=False):
    summary={}
    for case,n in zip('ABCD',(97,211,121,211)):
        folder=base/case
        doc=json.loads((folder/'trace.json').read_text('utf8'))
        meta=doc['meta']
        frames=doc['frames']
        check(meta['case']==case and meta['disabled']=='none' and len(frames)==n,case+' scope')
        hashes=[]
        for i,f in enumerate(frames):
            at=int(f['atUs'])
            check(abs(at*30-i*1000000)<30,f'{case} timestamp {i}')
            t=at
            if case=='A':
                t=at if at<800000 else (1600000-at if at<1200000 else at+400000)
            if case=='D':
                t=at-max(0,min(500000,at-1500000))
            check(str(t)==f['logicalUs'],f'{case} logical time {i}')
            generation=1+(case=='A' and i>=48)+(case=='D' and i>=105)+(case=='D' and i>=150)
            check(f['uploadedGeneration']==f['generation']==generation,f'{case} generation {i}')
            if case in 'AD':
                check(f['frame']==(t*30//1000000)%60,f'{case} sequence {i}')
            if case in 'BD':
                check(len(f['joints'])==(20 if case=='B' else 21),'lamb rig')
                check(f['eye']==int(2000000<=t%3000000<2120000),'blink')
                check(f['slots']==['boots','cream','coral' if t<4000000 else 'mint','ears','smile','eyes'],'slot order')
                check(f['phaseUs']==str(t%2000000),'costume changed phase')
                check(f['state']==('tap' if 5000000<=t<6000000 else 'idle'),'tap state')
            path=folder/f['image']
            with Image.open(path) as img:
                check(list(img.size)==meta['size'],'resolution')
                img.verify()
            hashes.append(checksum(path))
        row=dict(samples=n,build=meta['build'],assetHash=meta['assetHash'],seed=meta['seedId'],
                 traceHash=checksum(folder/'trace.json'),imageSet=hashlib.sha256(''.join(hashes).encode()).hexdigest())
        if case=='A':
            check([f['frame'] for f in frames[24:37]]==list(range(24,12,-1))+[48],'reverse and seek')
            check(len(set(hashes))==60,'60 distinct frames')
            check([f['events'] for f in frames if f['events']]==[['reverse'],['seek'],['surface']],'A events')
            row['pixelLedger']=meta['pixelLedger']
            check(meta['pixelLedger']['rollingPeakBytes']==42470400,'rolling pixel budget')
        if case=='B':
            check([frames[i]['events'] for i in (60,90,120,150,180)]==[
                ['2000000:blink'],['3000000:wind'],['outfit'],['5000000:blink','touch'],['settle']],'B events')
            check(frames[165]['joints']['body']['p'][1]>.27,'touch response')
            tip=[f['keypoints']['tipL'] for f in frames]
            row['windTipTravelPx']=math.dist(tip[90],tip[106])
            check(row['windTipTravelPx']>5,'no ear movement')
            row['outfitStepPx']=math.dist(tip[119],tip[120])
            check(row['outfitStepPx']<10,'abrupt outfit pose')
        if case=='C':
            check(all(f['baked']==(30<=i<60) and f['state']==('run' if i>=60 else 'walk')
                      for i,f in enumerate(frames)),'playback modes')
            check([e for f in frames for e in f['events'] if e.startswith('step:')]==
                  ['step:'+str(250000+i*500000) for i in range(12)],'step counts')
            row['maxSlipM']=max(f['footSlipM'] for f in frames)
            check(row['maxSlipM']<=.01,'planted foot drift')
            row['boundaryStepM']=max(math.dist(frames[i-1]['joints'][bone]['p'],frames[i]['joints'][bone]['p'])
                                     for bone in ['base.LFoot','base.RFoot','long.LFoot','long.RFoot'] for i in (30,60))
            check(row['boundaryStepM']<.12,'bake discontinuity')
            for mode in ('ik','compression','root'):
                other=simulate('C',int(meta['seedId']),mode)
                check([v['events'] for v in other]==[v['events'] for v in frames],mode+' changed events')
                row[mode+'Off']=dict(maxSlipM=max(f['footSlipM'] for f in other),
                    root=other[-1]['roots']['base.']['p'],
                    maxDeltaM=max(math.dist(f['joints'][key]['p'],g['joints'][key]['p'])
                                  for f,g in zip(frames,other) for key in f['joints']))
            check(row['ikOff']['maxSlipM']>.01 and row['rootOff']['root']==[0,0,0],'ablation')
        if case=='D':
            for a,b in zip(frames,simulate('D',int(meta['seedId']),'crystal'),strict=True):
                check({k:v for k,v in a['joints'].items() if k!='crystal'}==b['joints']
                      and a['frame']==b['frame'] and a['events']==b['events'],'cross-layer interference')
            check(len(set(hashes[45:61]))==1,'pause changed pixels')
            check([frames[i]['events'][0] for i in (45,60,105,150)]==
                  ['pause','resume','trim','recreate'],'D events')
            check(all(a['wind']==b['wind'] and a['joints']==b['joints']
                      for a,b in zip(frames,simulate('D',int(meta['seedId'])))),'nondeterministic replay')
        if video:
            import subprocess
            target=base/(case+'.mp4')
            subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-framerate','30',
                '-i',str(folder/'%04d.png'),'-frames:v',str(n),'-vf','scale=632:1400' if case=='A' else 'null',
                '-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(target)],check=True)
            row['videoHash']=checksum(target)
        summary[case]=row
        print(case,n,'CPU checks passed',flush=True)
    check(len({r['build'] for r in summary.values()})==1,'mixed binaries')
    (base/'summary.json').write_text(json.dumps(summary,indent=2)+'\n','utf8')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',type=Path,default=Path('out/replay'))
    parser.add_argument('--video',action='store_true')
    args=parser.parse_args()
    inspect(args.base,args.video)
