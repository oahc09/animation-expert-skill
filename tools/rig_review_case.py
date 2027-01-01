"""Evaluate correction triage only after freezing all cross-family-group prompts. Assets are retrospective, not human review."""
import argparse,json,hashlib
from pathlib import Path
from tools.compound_hoof import predict
from tools.shape_donor_bank import choose,world
from tools.quad_sections_case import skel
from tools.quad_rig_case import score
from tools.shape_donor_bank_case import GROUP
from tools.rig_control_layout import export
import numpy as np,subprocess
def experimental_review(tri,rig,bank,family,pins=None):
    """Rejected triage experiment. Do not expose as automatic repair in the end-user interface."""
    out=choose(tri,rig,bank,family,pins=pins); labels=[x['label'] for x in out['donorRanking']];records={x['label']:x for x in bank}
    from tools.calibrated_sections import apply
    c=[(None,k,records[k]) for k in labels]
    # Disagreement is measured exclusively from distinct available donors, before any target reference is read.
    # Do not call agreement confidence: a whole source collection can share the same wrong anatomical convention.
    available=[apply(rig,d['prior'],family) for _,_,d in c];keys=[v['id'] for v in out['nodes']]
    positions=np.array([[v['world'] for v in candidate['nodes']] for candidate in available]);diag=np.linalg.norm(np.diff(rig['worldBounds'],axis=0))
    span=np.max(np.linalg.norm(positions-positions[:1],axis=2),axis=0)/diag
    out['review']={'relativeTo':'mesh AABB diagonal','reason':'joint proposals from other anatomically plausible donors differ from the selected one by more than the fixed 5% position budget','donorCount':len(c),'insufficientForComparison':len(c)<2,'maxChangeRelativeToSelected':dict(zip(keys,map(float,span))),'inspectFirst':[k for j,k in sorted(enumerate(keys),key=lambda x:(-span[x[0]],x[1])) if span[j]>.05 and k not in (pins or {})],'pinned':sorted(pins or {}),'scope':'prior disagreement only, not an estimate of true error; unflagged joints can still be wrong'}
    return out

def run(old,new,out,three):
    out.mkdir(parents=True,exist_ok=False);get=lambda p:json.loads(p.read_bytes());save=lambda p,v:p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
    bank=get(Path('fixtures/rig/quaternius-shape-donors.json'));layout=get(Path('fixtures/rig/quaternius-family-control-layout.json'));family=layout['family'];rows={}
    for k in GROUP:
        d=old/k
        if not d.is_dir():d=new/k
        tri=get(d/'unlabeled-surface.json');r=predict(tri);pool=[b for b in bank if GROUP[b['label']]!=GROUP[k]]
        q=experimental_review(tri,r,pool,family);save(out/(k+'-before.json'),q);rows[k]=(d,tri,r,pool)
    results={}
    for k,(d,tri,r,pool) in rows.items():
        before=get(out/(k+'-before.json'));q,edges,_=skel(get(d/'authored-pivots.score-only.json'))
        def scored(rig):
            w=world(rig);diag=np.linalg.norm(np.diff(rig['worldBounds'],axis=0));wrong={i for i in w if np.linalg.norm(w[i]-q[i])>diag*.05};return wrong,sum(a not in wrong and b not in wrong for a,b in edges)
        wrong,e=scored(before);requests=before['review']['inspectFirst'];pins={id:q[id].tolist() for id in requests} # simulated exact correction, NOT real editor data
        after=choose(tri,r,pool,family,pins=pins);w0=world(before);w1=world(after);assert all(np.array_equal(w1[i],pins[i] if i in pins else w0[i]) for i in w0)
        g=out/(k+'.gltf');save(g,export(after,layout,family));ap=out/(k+'-after.json');save(ap,after)
        ck=json.loads(subprocess.check_output(['node','tools/check-gltf-control-layout.mjs',str(three),str(ap),str(g)]));assert dict(ck['deformEdges'])=={a:b for a,b in edges}
        rem,ea=scored(after);results[k]=dict(frozenPromptSHA256=hashlib.sha256((out/(k+'-before.json')).read_bytes()).hexdigest(),requests=requests,automaticWrong=sorted(wrong),flaggedWrong=sorted(set(requests)&wrong),unflaggedWrong=sorted(rem),beforeEdges=e,afterExactCorrectionsEdges=ea,simulatedExactPins=len(pins))
    save(out/'result.json',dict(protocol='whole species group held out; geometry + other-group donors only; freeze all requests before target labels; exact source corrections simulated after freeze; no human or independent signatures',perTarget=results))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for s in ('old','new','out','three'):p.add_argument(s,type=Path)
    a=p.parse_args();run(a.old,a.new,a.out,a.three)
