"""Run actual bounded host checks from the public CLI, log each command and preserve failure codes."""
import json,os,shutil,subprocess,sys
from pathlib import Path
from tools.routing import ROOT


def execute(names,out):
    out=Path(out).resolve()
    if not out.is_relative_to((ROOT/'out').resolve()):raise ValueError('host run output must be below project out/')
    out.mkdir(parents=True,exist_ok=True)
    # Older partial runs are evidence too; never overwrite or delete them on a retry.
    import tempfile
    out=Path(tempfile.mkdtemp(prefix='run-',dir=out))
    py=sys.executable;node=shutil.which('node');ctest=shutil.which('ctest');npm=shutil.which('npm.cmd' if os.name=='nt' else 'npm')
    test=lambda pattern:[py,'-m','unittest','discover','-s','tests','-p',pattern]
    mod=lambda name,d:[py,'-m','tools.'+name,'--out',str(out/d)]
    scripts={
      'unit':[[ctest,'--test-dir','out/cpu','--no-tests=error','--output-on-failure'],test('test_*.py')],
      'differential':[test('test_volumetric_binding.py'),mod('gles_skin_probe','palette.json'),mod('gles_packet_probe','packets')],
      'visual':[mod('wardrobe','wardrobe'),mod('deform_portfolio','deform'),mod('quality_gate','quality')],
      'negative':[test('test_planar_deform.py'),test('test_capability_advisor.py'),test('test_candidate_release.py')],
      'continuity':[[node,'adapters/web/check-transitions.mjs'],[node,'adapters/web/check-property-tracks.mjs']],
      'gesture':[[node,'adapters/web/check-transitions.mjs']],'vector':[mod('vector_case','vector')],
      'signal':[[node,'adapters/web/check-face-signals.mjs']],'face':[mod('responsive_lamb','lamb')],
      'fullbody':[mod('camera_character','camera')],'camera':[mod('camera_character','camera')],
      'import':[test('test_dragonbones_asset.py'),test('test_rig_import.py')],
      'edit':[[node,'adapters/web/check-vector-lab.mjs']],'undo':[[node,'adapters/web/check-vector-lab.mjs']],
      'roundtrip':[mod('vector_case','vector')]}
    if not names or len(set(names))!=len(names) or any(s not in scripts for s in names):raise ValueError('unknown or duplicate host suite')
    commands=[]
    for name in names:
        for cmd in scripts[name]:
            if cmd not in commands:commands.append(cmd)
    if any(c[0]==node for c in commands) or 'vector' in names or 'roundtrip' in names or 'face' in names:
        commands.insert(0,[npm,'--prefix','adapters/web','run','build'])
    rows=[]
    for i,c in enumerate(commands):
        if c[0] is None:code=2;log='missing required executable'
        else:
            env=dict(os.environ);env['PATH']=str(Path(py).parent)+os.pathsep+env['PATH']
            if sys.platform.startswith('linux') and not env.get('DISPLAY') and not env.get('WAYLAND_DISPLAY'):
                env.setdefault('EGL_PLATFORM','surfaceless');env.setdefault('PYOPENGL_PLATFORM','egl')
            try:r=subprocess.run(c,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);code=r.returncode;log=r.stdout
            except FileNotFoundError as ex:code=2;log=str(ex)
        p=out/f'command-{i:02d}.log';p.write_text(log,encoding='utf8')
        rows.append({'argv':c,'returnCode':code,'log':p.name})
        if code:break
    result={'scope':'host-only; software render and deterministic injected input are not physical acceptance','suites':names,'steps':rows}
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(out/'result.json')
    return 0 if all(r['returnCode']==0 for r in rows) else rows[-1]['returnCode'] if rows[-1]['returnCode'] in (2,3) else 1
