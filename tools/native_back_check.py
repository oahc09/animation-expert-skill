"""Compile the native callback against an authorized Android SDK; run only the independent JVM gesture harness."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'adapters/android/src/main/java/org/animlab'
def run(jar,out):
    out.mkdir(parents=True,exist_ok=False);host=out/'host';sdk=out/'android';host.mkdir();sdk.mkdir()
    javac=[shutil.which('javac')] if shutil.which('javac') else ['java','-m','jdk.compiler/com.sun.tools.javac.Main'];javap=[shutil.which('javap')] if shutil.which('javap') else ['java','-m','jdk.jdeps/com.sun.tools.javap.Main']
    def run(c):
        proc=subprocess.run(list(map(str,c)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if proc.returncode:raise RuntimeError(proc.stdout)
        return proc.stdout
    run([*javac,'-source','17','-target','17','-d',host,SRC/'BackGestureCurve.java',ROOT/'tests/java/org/animlab/BackGestureCheck.java'])
    core=run(['java','-cp',host,'org.animlab.BackGestureCheck']).strip()
    src=sorted(SRC.glob('*.java'));run([*javac,'-source','17','-target','17','-cp',jar,'-d',sdk,*src])
    interface=run([*javap,'-p','-classpath',sdk,'org.animlab.NativeBackPreview$Preview34$1']);lookup=run([*javap,'-classpath',jar,'android.window.OnBackAnimationCallback','android.window.OnBackInvokedCallback'])
    methods=['onBackStarted(android.window.BackEvent)','onBackProgressed(android.window.BackEvent)','onBackCancelled()','onBackInvoked()'];assert all(('void '+m+';') in interface and ('void '+m+';') in lookup for m in methods)
    report={'sourceCount':len(src),'javac':run([*javac,'-version']).strip(),'jvm':run(['java','-version']).splitlines()[0],'languageTarget':'source/target 17; host VM version reported separately','platformJarSHA256':hashlib.sha256(jar.read_bytes()).hexdigest(),'compiledMethods':methods,'coreJVM':core,'deviceDeliveredCallbacks':None,'screenPresentation':None,'scope':'compiled all native app Java sources against Android platform 35; ran source gesture state transitions in a host JVM, not an OS dispatch or a phone'}
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--android-jar',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();run(a.android_jar,a.out)
