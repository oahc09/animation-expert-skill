"""Run on a dedicated test device with the lab installed. Collect app-only logs."""
import argparse
import json
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
import sys
from tools.device_privacy import redact, short_id

parser = argparse.ArgumentParser()
parser.add_argument('--serial',required=True)
parser.add_argument('--cycles',type=int,default=100)
parser.add_argument('--recreates',type=int,default=20)
parser.add_argument('--out',type=Path,required=True)
args = parser.parse_args()
if not args.serial:
    parser.error('empty device serial')
if min(args.cycles,args.recreates)<0:
    parser.error('cycle counts must be nonnegative')
adb = ['adb','-s',args.serial]
app = 'org.animlab'
activity = app+'/.MainActivity'


def shell(*cmd):
    return subprocess.check_output(adb+['shell',*cmd],timeout=30,text=True,stderr=subprocess.STDOUT).strip()


def run():
    shell('am','start','-W','-S','-n',activity)
    pid = shell('pidof',app)
    if not pid.isdecimal():
        raise RuntimeError('No live app process')
    width,height = map(int,re.findall(r'(\d+)x(\d+)',shell('wm','size'))[-1])
    info = dict(deviceId=short_id(args.serial),model=redact(shell('getprop','ro.product.model'),args.serial),
                emulator=shell('getprop','ro.kernel.qemu')=='1' or args.serial.startswith('emulator-'),
                pid=pid,switches=0,resumes=0,recreates=0,created=0,released=0,draws=0,destroys=0)
    start = time.monotonic()
    lines = queue.Queue()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    log = subprocess.Popen(adb+['logcat','--pid='+pid,'-v','raw','-s','AnimLab:I','AndroidRuntime:E'],
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace')
    def follow():
        for line in log.stdout:
            lines.put(line.strip())
    threading.Thread(target=follow,daemon=True).start()
    with args.out.with_suffix('.log').open('w',encoding='utf8') as stream:
        def wait(pattern):
            deadline=time.monotonic()+15
            while True:
                try:
                    line=lines.get(timeout=max(0,deadline-time.monotonic()))
                except queue.Empty:
                    raise RuntimeError('missing '+pattern) from None
                print(redact(line,args.serial),file=stream,flush=True)
                if re.search('FATAL|FAILED|failed|Exception',line):
                    raise RuntimeError(line)
                if line.startswith('destroy '):
                    if line!='destroy inFlight=0 packets=0':
                        raise RuntimeError(line)
                    info['destroys']+=1
                m=re.fullmatch(pattern,line)
                if m:
                    return m
        def frame():
            gen=wait(r'created generation=(\d+) glObjects=5')[1]
            info['created']+=1
            wait(r'draw generation='+gen+r' scene=\d+')
            info['draws']+=1
        def released():
            wait(r'release generation=\d+ glObjects=0')
            info['released']+=1
        try:
            info['feedback']=redact(wait(r'feedback uniform\+texture .*')[0],args.serial)
            frame()
            for i in range(args.cycles):
                if not shell("dumpsys window displays | grep 'mCurrentFocus.*org.animlab/'"):
                    raise RuntimeError('lab must be foreground')
                shell('input','tap',str(width//2),str(height//2))
                scene,gen=wait(r'switch scene=(\d+) generation=(\d+)').groups()
                wait('draw generation='+gen+' scene='+scene)
                info['switches']+=1
                info['draws']+=1
            for i in range(args.cycles):
                shell('input','keyevent','KEYCODE_HOME')
                released()
                shell('am','start','-W','-n',activity)
                frame()
                info['resumes']+=1
            for i in range(args.recreates):
                # NEW_TASK | CLEAR_TASK replaces the Activity without force-stopping the process.
                shell('am','start','-W','-f','0x10008000','-n',activity)
                released()
                wait(r'feedback uniform\+texture .*')
                frame()
                # The previous worker can finish before or after the new GL thread.
                if info['destroys']==i:
                    wait('destroy inFlight=0 packets=0')
                if info['destroys']!=i+1:
                    raise RuntimeError('unexpected Activity destruction count')
                info['recreates']+=1
            shell('am','send-trim-memory',app,'RUNNING_LOW')
            shell('input','keyevent','KEYCODE_BACK')
            released()
            wait('destroy inFlight=0 packets=0')
            info['destroyed']=True
        finally:
            log.terminate()
            log.wait(timeout=5)
            info['seconds']=time.monotonic()-start
            args.out.write_text(json.dumps(info,indent=2)+'\n','utf8')
            print(info,flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        print(redact(str(error),args.serial),file=sys.stderr)
        raise SystemExit(1) from None
