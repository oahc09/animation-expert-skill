"""A score-only comparison of a saved prediction and the source VRMC_vrm.humanoid contract."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.quad_rig_case import score
from tools.human_horizontal_pose import predict
def run(root,out):
    out.mkdir(parents=True,exist_ok=False);p=root/'OfficialVRM';file=p/'horizontal-v1-before-author-truth.json'
    r=json.loads(file.read_bytes());human=json.loads((p/'humanoid-roles.score-only.json').read_bytes())
    alias={'body':'hips','chest':'upperChest' if 'upperChest' in human else 'chest','neck':'neck','head':'head'}
    for side in ('left','right'):
        s='plus' if human[side+'UpperArm']['world'][0]>human['hips']['world'][0] else 'minus'
        for k,v in [('Hip','UpperLeg'),('Knee','LowerLeg'),('Ankle','Foot'),('Arm','UpperArm'),('Elbow','LowerArm')]:alias[s+k]=side+v
    orig={n:par for n,par,_ in json.loads((p/'authored-pivots.score-only.json').read_bytes())};by={human[v]['name']:k for k,v in alias.items()};edges=set()
    for n,k in by.items():
        parent=orig[n]
        while parent in orig and parent not in by:parent=orig[parent]
        if parent in by:edges.add((k,by[parent]))
    target={k:np.array(human[v]['world']) for k,v in alias.items()};s=score(r,target,edges)
    t=np.array(json.loads((p/'unlabeled-surface.json').read_bytes()));lo=t.min((0,1));hi=t.max((0,1));C=t.mean(1);H=hi[1]-lo[1];mid=(hi[0]+lo[0])/2;rejected={}
    for name,mask in [('lossOfOneArm',(C[:,0]>mid+.17*H)&(C[:,1]>lo[1]+.58*H)),('lossOfOneShin',(C[:,0]>mid)&(C[:,1]<lo[1]+.32*H))]:
        rr=predict(t[~mask]);assert mask.any() and rr['decision']=='REVIEW';rejected[name]=dict(removedTriangles=int(mask.sum()),reason=rr['reason'])
    for a in ('CesiumMan','RiggedFigure'):
        q=json.loads((root/a/'horizontal-v1-before-author-truth.json').read_bytes());assert q['decision']=='REVIEW';rejected[a+'WrongPose']=q['reason']
    shift=np.array([4.5,-1.25,2.]);scale=2.2;rig=predict(t*scale+shift);assert rig['decision']=='CANDIDATE';base={n['id']:np.array(n['world']) for n in r['nodes']}
    delta=max(np.linalg.norm((np.array(n['world'])-shift)/scale-base[n['id']]) for n in rig['nodes'])
    img=Image.new('RGB',(480,470),'#14252e');dr=ImageDraw.Draw(img);project=lambda pt:(240+(float(pt[0])-mid)/H*430,445-(float(pt[1])-lo[1])/H*410)
    for face in t[np.argsort(t[:,:,2].mean(1))]:dr.polygon([project(v) for v in face],fill='#526b75')
    for a,b in edges:dr.line([project(target[a]),project(target[b])],fill='#ffbf68',width=5)
    for n in r['nodes']:
        if n['parent']:dr.line([project(base[n['id']]),project(base[n['parent']])],fill='#5ce8df',width=2)
    dr.text((12,10),'pixiv sample | amber: humanoid, cyan: unlabeled geometry',fill='white');img.save(out/'overlay.webp',lossless=True)
    (out/'score.json').write_text(json.dumps(dict(scope='input shape observed when designing the horizontal mode; author-humanoid poses/roles opened only after prediction frozen; not a blind human evaluator',predictionSHA256=hashlib.sha256(file.read_bytes()).hexdigest(),triangleCount=len(t),mappedRoles=alias,truthEdges=len(edges),scores=s,rejected=rejected,uniformTransformWorldDrift=delta),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();run(a.root,a.out)
