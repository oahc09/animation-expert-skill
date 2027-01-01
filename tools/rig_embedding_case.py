"""Six independently drawn rigging cases. The extractor receives only the bitmap and a separate class template."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image,ImageDraw
from scipy.optimize import linear_sum_assignment
from tools.rig_embedding import embed,validate

# Parent index and normalized silhouette-box prior learned from a separate rest pose.
TOPO={
 'biped':(['chest','head','leftHand','rightHand','pelvis','leftFoot','rightFoot'],[-1,0,0,0,0,4,4],
          [[.5,.34],[.5,.06],[.07,.40],[.94,.40],[.5,.63],[.22,.94],[.78,.94]]),
 'quadruped':(['hip','rearFoot','tail','shoulder','frontFoot','muzzle'],[-1,0,0,0,3,3],
       [[.28,.46],[.25,.93],[.05,.25],[.69,.42],[.67,.94],[.95,.13]]),
 'tailed':(['hip','leftFoot','tail','chest','nose','arm'],[-1,0,0,0,3,3],
       [[.45,.67],[.31,.94],[.05,.61],[.60,.36],[.72,.08],[.94,.46]]),
 'garment':(['waist','leftHem','centreHem','rightHem'],[-1,0,0,0],[[.53,.10],[.06,.82],[.49,.95],[.93,.79]])}
TARGET={'biped':[(63,41),(68,13),(15,57),(112,48),(61,74),(35,110),(99,107)],
 'quadruped':[(44,49),(28,100),(13,25),(80,52),(90,103),(117,29)],
 'tailed':[(56,70),(42,111),(10,53),(74,43),(88,12),(115,57)],
 'garment':[(64,21),(15,87),(60,109),(113,79)]}

def fixture(kind):
    base='tailed' if kind in ('detached','occluded') else kind
    names,parents,priors=TOPO[base];p=TARGET[base]
    mask=Image.new('L',(128,128));d=ImageDraw.Draw(mask)
    for i,pt in enumerate(p):
        if parents[i]>=0:d.line([p[parents[i]],pt],fill=255,width=9)
        x,y=pt;d.ellipse((x-4,y-4,x+4,y+4),fill=255)
    if kind=='detached':d.ellipse((100,85,113,95),fill=255)
    if kind=='occluded':d.rectangle((78,15,99,29),fill=0)
    template=[dict(id=name,xy=prior,parent=(names[k] if k>=0 else None)) for name,k,prior in zip(names,parents,priors)]
    gt=[dict(id=name,xy=list(pt),parent=(names[k] if k>=0 else None)) for name,k,pt in zip(names,parents,p)]
    return np.asarray(mask)>0,template,gt


def metrics(points,edges,gt,diag):
    """One-to-one PCK, rejects/missing joints count against denominator. Compare undirected geometric adjacency separately."""
    g=np.array([n['xy'] for n in gt]);p=np.array(points)
    ds=np.linalg.norm(p[:,None,:]-g[None,:,:],axis=2)
    r,c=linear_sum_assignment(ds);matched={i:j for i,j in zip(r,c) if ds[i,j]<=.05*diag}
    ground={tuple(sorted((j,next(i for i,v in enumerate(gt) if v['id']==n['parent'])))) for j,n in enumerate(gt) if n['parent'] is not None}
    observed={tuple(sorted((matched[i],matched[j]))) for i,j in edges if i in matched and j in matched}
    return dict(matched=len(matched),joints=len(gt),pck05=len(matched)/len(gt),
        spatialEdgeF1=2*len(ground&observed)/(len(ground)+len(edges)),additionalOrMisplaced=len(p)-len(matched),
        missingOrMisplaced=len(gt)-len(matched))


def run(out):
    out.mkdir(parents=True,exist_ok=True);rows=[];sheet=Image.new('RGB',(3*256,2*280),'#152029')
    for k,kind in enumerate((*TOPO,'detached','occluded')):
        m,t,gt=fixture(kind);res=embed(m,t);y,x=np.where(m);diag=np.hypot(np.ptp(x),np.ptp(y))
        g=res['geometry'];gp=[np.mean(n['pixels'],axis=0) for n in g['nodes']];edges=[(e['source'],e['target']) for e in g['edges']]
        record=dict(group=kind,decision=res['status'],why=res.get('reason'),geometry=metrics(gp,edges,gt,diag))
        i=Image.fromarray(np.where(m[:,:,None],[[[127,151,170]]],[[[19,34,47]]]).astype('uint8')).resize((256,256),Image.Resampling.NEAREST)
        d=ImageDraw.Draw(i)
        for n in gt:
            xx,yy=np.array(n['xy'])*2;d.ellipse((xx-6,yy-6,xx+6,yy+6),outline='#ffbf54',width=2)
        if res['status']=='CANDIDATE':
            for mode in ('nodes','baseline'):
                proposal=res[mode];p=[n['xy'] for n in proposal];names={n['id']:i for i,n in enumerate(proposal)}
                ee=[(names[n['id']],names[n['parent']]) for n in proposal if n['parent']]
                record[mode]=metrics(p,ee,gt,diag)
                by_id={n['id']:n for n in gt};accepted=[n['id'] for n in proposal if np.linalg.norm(np.subtract(n['xy'],by_id[n['id']]['xy']))<=.05*diag]
                true={(n['id'],n['parent']) for n in gt if n['parent']};pred={(n['id'],n['parent']) for n in proposal if n['parent']}
                hit=sum(i in accepted and j in accepted for i,j in true&pred)
                record[mode].update(namedPCK=len(accepted)/len(gt),directedParentEdgeF1=2*hit/(len(true)+len(pred)),oracleAnchorCorrectionsNeeded=len(gt)-len(accepted))
            for n in res['nodes']:
                xx,yy=np.array(n['xy'])*2;d.ellipse((xx-3,yy-3,xx+3,yy+3),fill='#37efe3')
        ox,oy=(k%3)*256,(k//3)*280;sheet.paste(i,(ox,oy));ImageDraw.Draw(sheet).text((ox+5,oy+260),kind+' '+res['status'],fill='white')
        rows.append(record)
    sheet.save(out/'overlay.png')
    report=dict(scope='authored class-level host validation; not independent labels or an ML model; orange=held-out joint / cyan=accepted candidate',groups=rows)
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().out),separators=(',',':')))
