"""Re-score the declared eight-asset development challenge without feeding targets into the tracker."""
import argparse,copy,hashlib,json,subprocess
from pathlib import Path
import numpy as np
from tools.compound_hoof import predict
from tools.calibrated_sections import apply
from tools.quad_rig_case import score
from tools.quad_sections_case import skel
from tools.rig_control_layout import export
from tools.score_calibrated_sections import ANIMALS

def read(p):return json.loads(p.read_bytes())
def save(p,obj):
    with p.open('x') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')
def run(root,out,three):
    out.mkdir(parents=True,exist_ok=False);family='Quaternius Ultimate Animals';prior=read(root/'locked-prior.json');layout=read(Path('fixtures/rig/quaternius-family-control-layout.json'))
    for k in ANIMALS:
        p=root/k;t=np.array(read(p/'unlabeled-surface.json'));r=predict(t);old=read(p/'untouched-baseline.json')
        assert old['decision']!='CANDIDATE' or r==old
        X=t.mean(axis=1);xmid=np.median(t[:,:,0]);lo=t.min((0,1));span=np.ptp(t,axis=(0,1));cut=(X[:,0]>xmid)&(X[:,2]>lo[2]+.5*span[2])&(X[:,1]<lo[1]+.3*span[1])
        assert cut.any() and predict(t[~cut])['decision']=='REVIEW'
        r=apply(r,prior,family);save(out/(k+'.json'),r)
        if r['nodes']:save(out/(k+'.gltf'),export(r,layout,family))
    rows=[]
    for k in ANIMALS:
        p=root/k;r=read(out/(k+'.json'));old=read(p/'frozen-calibrated.json')
        q,truth,_=skel(read(p/'authored-pivots.score-only.json'))
        row={'id':k,'baselineState':old['decision'],'newState':r['decision'],'missingForefoot':'REVIEW','frozenSHA256':hashlib.sha256((out/(k+'.json')).read_bytes()).hexdigest()}
        if r['nodes']:
            loaded=json.loads(subprocess.check_output(['node','tools/check-gltf-control-layout.mjs',str(three),str(out/(k+'.json')),str(out/(k+'.gltf'))]))
            verified=copy.deepcopy(r);edges=dict(loaded['deformEdges'])
            for n in verified['nodes']:n['parent']=edges.get(n['id'])
            scored=score(verified,q,truth);row.update(jointHits=scored['acceptedJoints'],jointN=len(q),edgeHits=scored['acceptedEdges'],edgeN=len(truth),edgeF1=scored['directedSpatialEdgeF1'],needsCorrection=scored['needsCorrection'],parser=loaded)
        rows.append(row)
    save(out/'result.json',{'scope':'post-hoc, already inspected eight models in the single Deer donor author family; not blind or source-independent','rows':rows})
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('out',type=Path);a.add_argument('three',type=Path);v=a.parse_args();run(v.root,v.out,v.three)
