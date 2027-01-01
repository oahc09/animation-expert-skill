"""Frozen rest-surface detector; its anonymous predictions exist before separate authored-bone readback."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.fox_motion import Fox
from tools.quad_rig_case import reference,score
from tools.quad_template import predict as older
from tools.quad_sections import predict
from tools.quad_landmarks import infer

def skel(ref):
    by={a:(b,np.array(c)) for a,b,c in ref};ids={'pelvis':'Back','chest':'Torso2'}
    for k,upper,bend,tip in [('fore','FrontUpperLeg','FrontLowerLeg','IKFrontLeg'),('hind','BackLeg','BackUpperLeg','IKBackLeg')]:
        for side in ('L','R'):
            lr='Plus' if by[upper+side][1][0]>0 else 'Minus'
            for key,node in [('Upper',upper),('Bend',bend),('Tip',tip)]:ids[k+lr+key]=node+side
    # IK feet are separate targets, not deform children: never invent four author edges.
    reverse={v:k for k,v in ids.items()};edges=set()
    for k,idx in ids.items():
        q=by[idx][0]
        while q in by and q not in reverse:q=by[q][0]
        if q in reverse:edges.add((k,reverse[q]))
    return {k:by[i][1] for k,i in ids.items()},edges,ids

def main(args):
    fx=Fox(args.khronos);fixtures=[('Khronos Fox',fx.p.reshape(-1,3,3),None)]
    for name in ('Deer','Stag','Fox'):
        p=args.others/name
        fixtures.append(('Quaternius '+name,np.array(json.loads((p/'unlabeled-surface.json').read_text())),p))
    results=[];snap=[];out=args.out;out.mkdir(parents=True,exist_ok=True)
    for name,faces,p in fixtures:
        r=predict(faces);frozen=hashlib.sha256(json.dumps(r).encode()).hexdigest()
        if p:
            original=json.loads((p/'section-v2-prediction.json').read_text())
            if original!=r:raise ValueError('frozen prediction changed; keep before/after records explicit')
            target,edges,ids=skel(json.loads((p/'authored-pivots.score-only.json').read_text()))
        else:target,edges=reference(fx);ids={}
        stats=score(r,target,edges) if r['nodes'] else None
        keep=~((faces.mean(1)[:,0]>(faces.min((0,1))[0]+faces.max((0,1))[0])*.5)&(faces.mean(1)[:,2]>(faces.min((0,1))[2]+faces.max((0,1))[2])*.5)&(faces.mean(1)[:,1]<faces.min((0,1))[1]+np.ptp(faces[:,:,1])*.20))
        bad=predict(faces[keep]);assert bad['decision']=='REVIEW' and not bad['nodes'],bad
        x=r['nodes'];pairs=[(n['id'],n['parent']) for n in x if n['parent']]
        outrow=dict(name=name,triangles=len(faces),decision=r['decision'],predictionBeforeScore=frozen,sectionCounts=r.get('sectionCounts'),semantics=ids or 'Khronos 14 reduced joints',authoredComparableEdges=len(edges),authoredEdges=sorted(edges),stats=stats,missingForefoot=bad['reason'])
        if name in ('Quaternius Deer','Quaternius Stag'):
            strict=infer(faces);assert strict['decision']=='REVIEW' and not strict['landmarks']
            outrow['firstStrictContourVersion']={k:strict[k] for k in ('decision','reason')}
        if p:
            matched=edges&set(pairs)
            good={name for name,e in (stats or {}).get('errorOverDiagonal',{}).items() if e<=.05}
            outrow['strictMatchedSpatialEdgesAmongAuthored']=sum(a in good and b in good for a,b in matched)
            outrow['assetSHA256']=hashlib.sha256(p.with_suffix('.glb').read_bytes()).hexdigest()
        else:
            old=older(faces,32)[0];outrow['baseline32']=score(old,target,edges);outrow['assetSHA256']=hashlib.sha256(args.khronos.read_bytes()).hexdigest()
        results.append(outrow);snap.append((name,faces,r,target,edges))
    # Projection for review; don't use rest-pose ground truth to fit geometry.
    board=Image.new('RGB',(800,630),'#14242e');draw=ImageDraw.Draw(board)
    for i,(name,faces,r,target,edges) in enumerate(snap):
        x=(i%2)*400;y=(i//2)*315;lo=faces.min((0,1));hi=faces.max((0,1));u=lambda p:np.array([p[2]+.32*p[0],-p[1]+.12*p[0]]);screen=np.array([u(v) for v in faces.reshape(-1,3)]);mi=screen.min(0);span=np.ptp(screen,axis=0);sc=min(370/span[0],255/span[1]);proj=lambda p:tuple((u(p)-mi)*sc+[x+12,y+32])
        for tri in faces[np.argsort(faces[:,:,0].mean(1))]:draw.polygon([proj(a) for a in tri],fill='#3c5260')
        for c,p in edges:draw.line([proj(target[c]),proj(target[p])],fill='#f2aa49',width=3)
        for a in target.values():
            xx,yy=proj(a);draw.ellipse((xx-2,yy-2,xx+2,yy+2),fill='#f2aa49')
        if r['nodes']:
            ns={n['id']:np.array(n['world']) for n in r['nodes']}
            for n in r['nodes']:
                if n['parent']:draw.line([proj(ns[n['id']]),proj(ns[n['parent']])],fill='#5cf0ca',width=1)
        draw.text((x+12,y+7),name+' | authored gold, rest-surface teal',fill='white')
    board.save(out/'overlay.webp',lossless=True)
    report=dict(coverage='Khronos Fox development case; interacting with Deer/Stag unlabeled contour defect before any reference scoring; separate Quaternius Fox holdout (same source family). Rigs and label provenance are not independent human review.',algorithmSHA256=hashlib.sha256(Path('tools/quad_sections.py').read_bytes()).hexdigest(),sources=dict(mirror='parrisdigital/repo-magical-kingdom@214dec451d66358af7be4df42ad44c9bdf0a8cb8',official='https://quaternius.com/packs/ultimateanimatedanimals.html'),cases=results)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    for r in results:print(r['name'],r['decision'],[r['stats']['acceptedJoints'],r['stats']['acceptedEdges'],r['authoredComparableEdges']] if r['stats'] else 'unrated')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--khronos',type=Path,required=True);p.add_argument('--others',type=Path,required=True);p.add_argument('--out',type=Path,required=True);main(p.parse_args())
