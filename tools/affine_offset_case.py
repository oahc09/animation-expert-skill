"""Reproduce an absolute constraint wrap regression without replacing either version's source."""
import argparse,json,subprocess,tempfile
from pathlib import Path
def run(old,new,glm,out):
    root=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as td:
        binary=str(Path(td)/'angles');rows={}
        for stage,src in [('prior',old),('candidate',new)]:
            subprocess.run(['c++','-std=c++17','-O2','-I'+str(glm),'-I'+str(root/'reference/cpp'),str(root/'tools/affine_offset_samples.cpp'),str(src),'-o',binary],check=True)
            rows[stage]=[list(map(float,r.split()))for r in subprocess.check_output([binary],text=True).splitlines()]
    match=lambda k,nextTurn:next(x[3]for x in rows[k]if x[:3]==[170,nextTurn,.5])
    if abs(match('prior',0)+95)>1e-8 or abs(match('candidate',0)-85)>1e-8 or abs(match('candidate',1)+95)>1e-8:raise ValueError('unexpected rotation profile')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps({'key':['offsetDeg','extraTurns','mix','worldAxisDeg'],'fixture':'absolute +170 to -170, z up, XY affine rotation; source offset +170 -> equivalent target 0 degrees','results':rows},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['prior','candidate','glm','out']:p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();run(a.prior,a.candidate,a.glm,a.out)
