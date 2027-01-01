"""Evaluate already frozen surface-only proposals and the optional *one donor* authoring prior."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.quad_rig_case import score
from tools.quad_sections_case import skel

ANIMALS=('Alpaca','Bull','Cow','Donkey','Horse','Husky','ShibaInu','Wolf')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def evaluate(root,out):
    files={k:(root/k/'untouched-baseline.json',root/k/'frozen-calibrated.json') for k in ANIMALS}
    if not all(p.is_file() for paths in files.values() for p in paths):raise ValueError('freeze every target before scoring any target')
    out.mkdir(parents=True,exist_ok=False)
    rows=[];sheet=Image.new('RGB',(840,4*182),'#17242c');d=ImageDraw.Draw(sheet)
    for i,(k,(base,pred)) in enumerate(files.items()):
        ss=[json.loads(p.read_bytes()) for p in (base,pred)];q,edges,ids=skel(json.loads((root/k/'authored-pivots.score-only.json').read_bytes()))
        faces=np.asarray(json.loads((root/k/'unlabeled-surface.json').read_bytes()));scores=[score(s,q,edges) if s['nodes'] else None for s in ss]
        rows.append(dict(asset=k,assetSHA256=digest(root/(k+'.glb')),baselineSHA256=digest(base),calibratedSHA256=digest(pred),triangles=len(faces),targetJoints=len(q),comparableDeformEdges=len(edges),scores=scores,reject=None if scores[1] else ss[1]['reason']))
        u=lambda p:np.stack((p[...,2]+.31*p[...,0],-p[...,1]+.08*p[...,0]),-1)
        flat=u(faces);lo=flat.min((0,1));span=np.ptp(flat.reshape(-1,2),axis=0);sc=min(390/span[0],145/span[1]);off=np.array([i%2*420+12,i//2*182+24])
        proj=lambda p:tuple((u(p)-lo)*sc+off)
        for t in faces[np.argsort(faces[:,:,0].mean(1))]:d.polygon([proj(v) for v in t],fill='#52656e')
        for c,p in edges:d.line([proj(q[c]),proj(q[p])],fill='#f5bb64',width=4)
        if ss[1]['nodes']:
            n={v['id']:np.array(v['world']) for v in ss[1]['nodes']}
            for v in ss[1]['nodes']:
                p=v['parent']
                if p:d.line([proj(n[v['id']]),proj(n[p])],fill='#53ead6',width=1)
        txt='REVIEW (no prediction)' if not scores[1] else str(scores[0]['acceptedJoints'])+' -> '+str(scores[1]['acceptedJoints'])+' / 14'
        d.text(tuple(off+[0,-17]),k+' | '+txt,fill='white')
    sheet.save(out/'eight-animals.webp',lossless=True)
    result=dict(source='https://github.com/trebeljahr/quaternius-showcase/tree/e47a86cdc6a7c57ea8c8e515602953da2e24c50e/public/glb/animals_pack',donor='Quaternius Deer, 14 original author joint positions; neither mesh nor pivots from an evaluation asset entered the prior',priorSHA256=digest(root/'locked-prior.json'),acceptedAssets=sum(bool(r['scores'][1]) for r in rows),totalAssets=len(rows),targetLocks=0,rows=rows)
    (out/'eight-animals.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();evaluate(a.root,a.out)
