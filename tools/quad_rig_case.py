"""Four-support fixture: static geometry-only prediction; separate authored inverse-bind scoring."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.fox_motion import Fox,SHA
from tools.quad_landmarks import infer
from tools.quad_template import predict

def reference(fx):
    # Used only AFTER all unassisted predictions were produced. X sign disambiguates author L/R naming.
    bind={int(node):np.linalg.inv(mat)[:3,3] for node,mat in zip(fx.nodes,fx.inv)}
    ids={'pelvis':4,'chest':6}
    for k,groups in [('fore',[(9,10,11),(12,13,14)]),('hind',[(18,19,21),(22,23,25)])]:
        for s,group in zip(('Minus','Plus'),sorted(groups,key=lambda g:bind[g[0]][0])):
            ids.update({k+s+b:e for b,e in zip(('Upper','Bend','Tip'),group)})
    upstream={j:i for i,n in enumerate(fx.g['nodes']) for j in n.get('children',[])};reverse={i:n for n,i in ids.items()};edges=[]
    for n,i in ids.items():
        j=upstream.get(i)
        while j is not None and j not in reverse:j=upstream.get(j)
        if j is not None:edges.append((n,reverse[j]))
    return {n:bind[i] for n,i in ids.items()},set(edges)

def score(r,target,edges):
    d=np.linalg.norm(np.ptp(r['worldBounds'],axis=0));err={};proposed=set()
    for n in r['nodes']:
        err[n['id']]=float(np.linalg.norm(target[n['id']]-n['world'])/d)
        if n['parent']:proposed.add((n['id'],n['parent']))
    good=set(k for k,v in err.items() if v<=.05);ok=sum(x in good and y in good for x,y in proposed&edges)
    return dict(PCK05=len(good)/len(err),acceptedJoints=len(good),directedSpatialEdgeF1=2*ok/(len(proposed)+len(edges)),acceptedEdges=ok,needsCorrection=sorted(set(err)-good),errorOverDiagonal=err)

def run(asset,out):
    if out.exists():raise FileExistsError(out)
    out.mkdir(parents=True);fx=Fox(asset);tri=fx.p.reshape(-1,3,3)
    # Predictor consumes only positions, independent of index, skin weights, joint data, or motion.
    candidates={(res,support):predict(tri,res,support)[0] for res in (32,48) for support in (False,True)}
    roi=infer(tri);target,edges=reference(fx);results=[]
    for (res,flag),r in candidates.items():results.append(dict(res=res,fourFootGeometry=flag,decision=r['decision'],score=score(r,target,edges)))
    # Separate assisted example: explicit pinning, not used by unassisted scores.
    rr,cc=predict(tri,48,True,pins={'pelvis':target['pelvis'].tolist()});assisted=score(rr,target,edges)
    if not any(n['id']=='pelvis' and n['locked'] and n['world']==target['pelvis'].tolist() for n in rr['nodes']):raise AssertionError('lock moved')
    lo,hi=tri.min((0,1)),tri.max((0,1));center=(lo+hi)/2
    # Remove the real right-forward lower leg: use only mesh bounds/side; never weights or IDs.
    xyz=tri.mean(1);keep=~((xyz[:,0]>center[0])&(xyz[:,2]>center[2])&(xyz[:,1]<lo[1]+.2*(hi[1]-lo[1])))
    amputed=infer(tri[keep])
    with_gap,_=predict(tri[keep],48,True)
    if with_gap['nodes'] or with_gap['decision']!='REVIEW':raise AssertionError('template silently substituted missing limb')
    if amputed['decision']!='REVIEW' or amputed['landmarks']:raise AssertionError('invented a removed paw')
    (out/'candidates.json').write_text(json.dumps({'suggestions':{str(k):c for k,c in candidates.items()},'assisted':rr},indent=2)+'\n')
    panel=Image.new('RGB',(820,310),'#182735');draw=ImageDraw.Draw(panel)
    for i,mode in enumerate((False,True)):
        def project(p):
            return (i*410+32+2.15*(p[2]-lo[2])+.53*p[0],245-2.55*(p[1]-lo[1])-.22*p[0])
        for face in tri[np.argsort(tri[:,:,0].mean(1))]:draw.polygon([project(v) for v in face],fill='#496271')
        ns={n['id']:n for n in candidates[48,mode]['nodes']}
        for n in ns.values():
            if n['parent']:draw.line([project(n['world']),project(ns[n['parent']]['world'])],fill='#70eec6',width=2)
        for a,b in edges:draw.line([project(target[a]),project(target[b])],fill='#ed9a44')
        for n,v in target.items():
            x,y=project(v);draw.ellipse((x-3,y-3,x+3,y+3),outline='#ffbc6c')
        draw.text((i*410+15,275),('shape only' if mode else 'fixed template')+'  |  estimated teal / authored orange', fill='white')
    panel.save(out/'rig.webp',lossless=True)
    data=dict(source=SHA,landmarks=roi,results=results,assistedOnePelvis=assisted,missingFoot={'trianglesRemoved':int((~keep).sum()),'result':amputed,'publishedRigNodes':len(with_gap['nodes'])},scope='Y-up Fox, 14 named joints / 13 reduced authored edges. Heights estimated without weight or joint inputs. One held-out rig, not a whole-anatomy generator. See CC BY 4.0 original credit in quadruped-edit document.')
    (out/'report.json').write_text(json.dumps(data,indent=2)+'\n');return data
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();d=run(a.asset,a.out);print([(r['res'],r['fourFootGeometry'],r['score']['acceptedJoints'],r['score']['acceptedEdges']) for r in d['results']])
