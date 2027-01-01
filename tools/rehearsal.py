"""Run the local acceptance checks in a fresh source tree. Never sign a release."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
APK=Path('adapters/android/build/outputs/apk/debug/AnimationLab-debug.apk')


def redact_paths(data):
    """Replace host prefixes without transcoding compiler output or changing line endings."""
    for path,label in ((ROOT,b'$PROJECT'),(Path.home(),b'$HOME')):
        for prefix in (str(path),path.as_posix(),str(path).replace('\\','\\\\')):
            data=data.replace(os.fsencode(prefix),label)
    return data


def main():
    os.chdir(ROOT)
    out=Path('out/rehearsal')
    if any(Path(p).exists() for p in ['out/cpu','out/replay','adapters/web/dist','adapters/android/build',out]):
        raise SystemExit('Use a new source directory without build or replay outputs.')
    out.mkdir(parents=True)
    def version(cmd):
        p=subprocess.run(cmd,capture_output=True,text=True,errors='replace',check=True)
        return (p.stdout or p.stderr).splitlines()[0]
    env=dict(os=platform.platform(),python=platform.python_version(),node=version(['node','-v']),
             cmake=version(['cmake','--version']),java=version(['java','-version']),adb=version(['adb','version']))
    doc=dict(scope='local-rehearsal',environment=env,steps=[],status='BLOCKED')
    def save():
        (out/'summary.json').write_text(json.dumps(doc,indent=2)+'\n','utf8')
    def run(label,cmd):
        args=cmd.split()
        if args[0]=='python':
            args[0]=sys.executable
        log=out/(label+'.log')
        print(label,cmd,flush=True)
        with log.open('wb') as stream:
            proc=subprocess.run(args,stdout=stream,stderr=subprocess.STDOUT,
                                env=dict(os.environ,PYTHONUTF8='1',PYTHONUNBUFFERED='1'))
        log.write_bytes(redact_paths(log.read_bytes()))
        doc['steps'].append(dict(command=cmd,exit=proc.returncode,log=log.name,
                                 sha256=hashlib.sha256(log.read_bytes()).hexdigest()))
        save()
        print(label,'exit',proc.returncode,flush=True)
        return proc.returncode
    run('doctor','python animctl doctor --check sources,toolchain,assets')
    run('unit','python -m unittest discover -s tests -v')
    run('evaluate','python animctl evaluate --suite routing,diagnosis,reconstruction')
    run('web','python animctl build --target web')
    if not run('cpu','python animctl build --target cpu'):
        run('tests','python animctl test --suite math,time,frame,rig,pose,graph,optimize')
        detail=Path('out/cpu/Testing/Temporary/LastTest.log')
        if detail.exists():
            (out/'ctest.log').write_bytes(redact_paths(detail.read_bytes()))
        if not run('replay','python animctl replay --case all --seed 42'):
            run('cases','python -m tools.case_checks')
            run('motion','python animctl verify --case all --scope motion --out out/verify-motion')
            run('images','python animctl verify --case all --reference fixtures/golden --out out/verify')
    if not run('android','python animctl build --target android'):
        doc['apk']=hashlib.sha256(APK.read_bytes()).hexdigest()
        run('notices','python -m tools.notices --apk '+APK.as_posix())
    codes={r['exit'] for r in doc['steps']}
    code=0 if codes=={0} else 1 if 1 in codes else 2 if codes-{0,3} else 3
    doc['status']={0:'PASS',1:'FAIL',2:'ERROR',3:'BLOCKED'}[code]
    save()
    return code


if __name__=='__main__':
    raise SystemExit(main())
