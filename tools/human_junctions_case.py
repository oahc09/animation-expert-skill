"""Audit frozen stages and run deliberate missing-limb controls; see docs/human-surface-junctions-2027-01-01.md."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.quad_rig_case import score
from tools.human_junctions import predict
from tools.score_upright_humans import truth,canonicalize
def run(root,out):
    out.mkdir(parents=True,exist_ok=False);rows=[];sheet=Image.new('RGB',(800,400),'#16252d')
    for i,name in enumerate(['CesiumMan','RiggedFigure','OfficialVRM']):
        p=root/name;t=np.array(json.loads((p/'unlabeled-surface.json').read_bytes()));lo=t.min((0,1));hi=t.max((0,1));center=t.mean(axis=1);h=hi[1]-lo[1]
        frozen=p/'frozen-junctions-before-vrm-score.json';r=json.loads(frozen.read_bytes())
        row=dict(asset=name,triangles=len(t),revisionSHA256=hashlib.sha256(frozen.read_bytes()).hexdigest(),decision=r['decision'],reason=r.get('reason'))
        if name=='OfficialVRM':
            row['scope']='previously used for expression/spring tests, not used for this upright-A-pose algorithm; measured refusal, no landmark scores';rows.append(row);continue
        q,e=truth(json.loads((p/'authored-pivots.score-only.json').read_bytes()));scores={}
        for k,path in [('cartoon','cartoon-before-reference.json'),('fixed','measured-before-reference.json'),('firstJunction','junctions-post-inspection.json'),('sustained','frozen-junctions-before-vrm-score.json')]:
            blob=(p/path).read_bytes();v=canonicalize(json.loads(blob));scores[k]={'status':v['decision'],'reason':v.get('reason'),'freezeSHA256':hashlib.sha256(blob).hexdigest(),'score':score(v,q,e) if v['nodes'] else None}
        negative={}
        for cut,mask in [('oneLeg',(center[:,0]>0)&(center[:,1]<lo[1]+.31*h)),('oneArm',(center[:,0]>lo[0]+.68*(hi[0]-lo[0]))&(center[:,1]>lo[1]+.47*h))]:
            assert mask.any();bad=predict(t[~mask]);assert bad['decision']=='REVIEW';negative[cut]=[int(mask.sum()),bad['reason']]
        row.update(scope='initial predictions frozen before opening bone positions; geometry-junction refinement developed on these same two related source rigs',scores=scores,missingPart=negative);rows.append(row)
        draw=ImageDraw.Draw(sheet);project=lambda pt:(i*400+200+float(pt[0])/h*337,375-(float(pt[1])-lo[1])/h*337)
        for face in t[np.argsort(t[:,:,2].mean(1))]:draw.polygon([project(v) for v in face],fill='#4b626c')
        for a,b in e:draw.line([project(q[a]),project(q[b])],fill='#efb55a',width=5)
        n={a['id']:a for a in r['nodes']}
        for k,b in n.items():
            if b['parent']:draw.line([project(b['world']),project(n[b['parent']]['world'])],fill='#58e9d1',width=2)
        draw.text((i*400+12,10),name+' | amber: author, cyan: surface',fill='white')
    sheet.save(out/'overlay.webp',lossless=True);(out/'report.json').write_text(json.dumps(dict(rows=rows,normalization='source AABB diagonal, PCK .05; directed matched hierarchy and both spatial endpoints for edge F1'),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();run(a.root,a.out)
