"""Retrospective folds of licensed CC0 meshes. Exclude targets and renamed geometry; additionally hold out whole species groups.
Fit/score split is auditable but these source models have already been examined and are NOT independent blind acceptance.
"""
import argparse,copy,hashlib,json,subprocess
from pathlib import Path
from tools.compound_hoof import predict
from tools.shape_donor_bank import choose,record
from tools.rig_control_layout import export
from tools.quad_sections_case import skel
from tools.quad_rig_case import score
from tools.calibrated_sections import apply
def get(p):return json.loads(p.read_bytes())
def save(p,d):
    with p.open('x') as f:json.dump(d,f,indent=2,allow_nan=False);f.write('\n')
GROUP={'Deer':'cervid','Stag':'cervid','Fox':'canid','Husky':'canid','ShibaInu':'canid','Wolf':'canid','Cow':'bovid','Bull':'bovid','Horse':'equid','Donkey':'equid','Alpaca':'camelid'}
def run(old,new,out,three):
    out.mkdir(parents=True,exist_ok=False);family='Quaternius Ultimate Animals';data={};bank={};layout=get(Path('fixtures/rig/quaternius-family-control-layout.json'))
    for name in GROUP:
        b=(old/name if (old/name).is_dir() else new/name);f=get(b/'unlabeled-surface.json');r=predict(f);data[name]=(b,f,r)
    for name,(b,f,r) in data.items():
        q,e,_=skel(get(b/'authored-pivots.score-only.json'));bank[name]=record(f,r,q,family,name)
    # Freeze every target from distinct donors. The choose() function is not given any reference joints of that target.
    for name,(b,f,r) in data.items():
        for key,allowed in [('by-asset',[i for i in bank if i!=name]),('by-group',[i for i in bank if GROUP[i]!=GROUP[name]])]:
            res=choose(f,r,[bank[i] for i in allowed],family);assert res['decision']=='CANDIDATE' and name not in {v['label'] for v in res['donorRanking']}
            save(out/(name+'-'+key+'.json'),res);save(out/(name+'-'+key+'.gltf'),export(res,layout,family))
    result={}
    for name,(b,f,r) in data.items():
        q,e,_=skel(get(b/'authored-pivots.score-only.json'));row={}
        for key in ('by-asset','by-group'):
            p=out/(name+'-'+key+'.json');rig=get(p);g=out/(name+'-'+key+'.gltf')
            check=json.loads(subprocess.check_output(['node','tools/check-gltf-control-layout.mjs',str(three),str(p),str(g)]))
            parents=dict(check['deformEdges']);adapted=copy.deepcopy(rig)
            for n in adapted['nodes']:n['parent']=parents.get(n['id'])
            scored=score(adapted,q,e);row[key]=dict(donor=rig['donorRanking'][0],sha256=hashlib.sha256(p.read_bytes()).hexdigest(),hits=scored['acceptedJoints'],edges=scored['acceptedEdges'],needsCorrection=scored['needsCorrection'],readback=check)
        result[name]=row
    save(out/'folds.json',{'scope':'Retrospective tests of a single CC0 authoring family. Each actual target excluded by label and normalized geometry; species-group folds additionally exclude the taxonomic group. No duplicate-color variants, no third-party blind evaluation.','groups':GROUP,'perTarget':result})
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('development','eight','out','three'):p.add_argument(k,type=Path)
    a=p.parse_args();run(a.development,a.eight,a.out,a.three)
