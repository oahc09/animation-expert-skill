"""Reproduce the host-only Android policy test; optional API-35 Java compilation."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import csv

ROOT=Path(__file__).resolve().parents[1]
PKG=ROOT/'adapters/android/src/main/java/org/animlab'
def run(out,android_jar=None):
    out.mkdir(parents=True,exist_ok=True)
    javac=[shutil.which('javac')] if shutil.which('javac') else ['java','-m','jdk.compiler/com.sun.tools.javac.Main']
    compile=javac+['-source','17','-target','17']
    classes=out/'host-classes';classes.mkdir(exist_ok=True)
    subprocess.run([*compile,'-d',str(classes),str(PKG/'PacingPolicy.java'),str(ROOT/'tests/java/org/animlab/PacingCheck.java')],check=True)
    log=subprocess.check_output(['java','-cp',str(classes),'org.animlab.PacingCheck',str(out/'callbacks.csv')],text=True)
    sources=list(sorted(PKG.glob('*.java')));compiled=False
    if android_jar:
        android=out/'api35-classes';android.mkdir(exist_ok=True)
        subprocess.run([*compile,'-cp',str(android_jar),'-d',str(android),*map(str,sources)],check=True);compiled=True
    with (out/'callbacks.csv').open() as f:rows=list(csv.DictReader(f))
    result=dict(scope='host policy with synthetic callback input; not physical Android or presentation',ratesHz=sorted({int(r['hz']) for r in rows}),samples=len(rows),
       hidden=sum(r['visible']=='false' for r in rows),hiddenDraws=sum(r['visible']=='false' and r['render_requested']=='true' for r in rows),
       requestedDraws=sum(r['render_requested']=='true' for r in rows),summary=log.strip(),compiledAndroidJavaUnits=len(sources) if compiled else None,
       thermal='injected levels, not measured hardware temperature',energyJoules=None,physicalPresentP95=None)
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--android-jar',type=Path);a=p.parse_args();run(a.out,a.android_jar)
