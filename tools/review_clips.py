"""Encode the verified device frames for independent motion review only."""
import argparse
import json
from pathlib import Path
import subprocess
from tools.release import SAMPLES
from tools.verification import digest


def export(folder,out):
    summary=json.loads((folder/'summary.json').read_bytes())
    if summary['status'] not in ('BLOCKED','COLLECTED'):
        raise ValueError('incomplete capture')
    out.mkdir(parents=True,exist_ok=False)
    index=dict(scope='motion-review',status='NOT_RUN',device=summary['device'],
               physical=summary['physical'],build=summary['build'],fps=30,clips={})
    for case,count in SAMPLES.items():
        source=folder/'frames'/case
        path=folder/'verify'/case/'report.json'
        report=json.loads(path.read_bytes())
        trace=source/'trace.json'
        meta=report['meta']
        if (digest(path)!=summary['files'][path.relative_to(folder.parent).as_posix()]
                or report['case']!=case or report['samples']!=count
                or report['status']!=('PASS' if summary['physical'] else 'BLOCKED')
                or report['issues']!=([] if summary['physical'] else
                                      [dict(atUs=None,reason='missing physical device evidence')])
                or any(meta[k]!=summary[k] for k in ('device','physical','build'))
                or report['inputs']['actual']!=digest(trace)):
            raise ValueError('unverified capture '+case)
        rows=json.loads(trace.read_bytes())['frames']
        if len(rows)!=count:
            raise ValueError('incomplete trace '+case)
        for i,row in enumerate(rows):
            name=f'{i:04}.png'
            if (row['image']!=name or abs(int(row['atUs'])-i*1e6/30)>1
                    or digest(source/name)!=report['inputs'][str(row['atUs'])][1]):
                raise ValueError('changed frame or cadence '+case+name)
        video=out/(case+'.mp4')
        subprocess.run(['ffmpeg','-v','error','-nostdin','-n','-framerate','30','-start_number','0',
                        '-i',source/'%04d.png','-frames:v',str(count),'-c:v','libx264','-crf','14',
                        '-pix_fmt','yuv420p','-movflags','+faststart',video],check=True)
        stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0',
                        '-show_entries','stream=nb_read_frames,width,height,avg_frame_rate','-of','json',video]))['streams'][0]
        if (int(stream['nb_read_frames'])!=count or stream['avg_frame_rate']!='30/1'
                or [stream['width'],stream['height']]!=meta['size']):
            raise ValueError('incorrect video '+case)
        index['clips'][case]=dict(frames=count,size=meta['size'],video=digest(video),trace=digest(trace))
        print(case,count,meta['size'],flush=True)
    (out/'index.json').write_text(json.dumps(index,indent=2)+'\n','utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--device-dir',required=True,type=Path)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    export(args.device_dir,args.out)
