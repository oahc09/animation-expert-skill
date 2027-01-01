import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools import robot_motion as robot
from tools.mesh_rig import fit
from tools.robot_raster import RobotRaster

# Fixed cartoon bipod proportions, authored for engineering evaluation (not an independent blind set).
# Positions are bbox-relative x,y,z. The fitter is NOT given source bone names/weights/parents.
SPEC=[
 ('body',None,[.50,.34,.52],6),('chest','body',[.50,.51,.50],10),('neck','chest',[.50,.67,.49],11),
 ('head','neck',[.50,.80,.50],12),('leftArm','chest',[.72,.57,.49],17),('leftElbow','leftArm',[.82,.43,.47],19),
 ('rightArm','chest',[.28,.57,.49],37),('rightElbow','rightArm',[.18,.43,.47],39),
 ('leftHip','body',[.67,.35,.50],55),('leftKnee','leftHip',[.69,.20,.50],57),('leftAnkle','leftKnee',[.68,.04,.45],59),
 ('rightHip','body',[.33,.35,.50],60),('rightKnee','rightHip',[.31,.20,.50],62),('rightAnkle','rightKnee',[.32,.04,.45],64)]
def mesh(asset):
    rr=RobotRaster(Path(asset));g=rr.g;rest=tuple(np.array([[x.get(k,d) for x in g['nodes']]]) for k,d in [('translation',[0,0,0]),('rotation',[0,0,0,1]),('scale',[1,1,1])])
    M=robot.matrices(g,rest)[0];soup=[]
    for node,p,t,_,skin,_,_ in rr.pr:
        if skin:
            j,inv,ix,w=skin;b=np.einsum('nikl,ni->nkl',(M[j]@inv)[ix],w);q=np.einsum('nij,nj->ni',b[:,:3,:3],p)+b[:,:3,3]
        else:q=p@M[node,:3,:3].T+M[node,:3,3]
        soup.append(q[t])
    return np.concatenate(soup),M,g
def score(r,M,g,key):
    diag=np.linalg.norm(np.subtract(*r['worldBounds']));pred={n['id']:n for n in r['nodes']};mapping={idx:name for name,_,_,idx in SPEC}
    pp={j:i for i,n in enumerate(g['nodes']) for j in n.get('children',[])}
    truth=set();success=set();errors={}
    for name,_,_,i in SPEC:
        err=float(np.linalg.norm(pred[name][key]-M[i,:3,3])/diag);errors[name]=err
        if err<=.05:success.add(name)
        j=pp.get(i)
        while j is not None and j not in mapping:j=pp.get(j)
        if j is not None:truth.add((name,mapping[j]))
    proposed={(n['id'],n['parent']) for n in r['nodes'] if n['parent'] is not None}
    good=[edge for edge in proposed&truth if all(a in success for a in edge)]
    return dict(namedPCK05=len(success)/len(SPEC),namedCorrect=len(success),directedSpatialEdgeF1=2*len(good)/(len(proposed)+len(truth)),jointErrors=errors,manualCorrectionCount=len(SPEC)-len(success))
def run(asset,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);tri,M,g=mesh(asset);tpl=[dict(id=n,parent=p,normalized=v) for n,p,v,_ in SPEC]
    results=[];fits=[]
    for resolution in (32,48):
        raw=fit(tri,tpl,resolution,align_trunk=True);fits.append(raw)
        results.append(dict(resolution=resolution,decision=raw['decision'],prior=score(raw,M,g,'prior'),alignedPrior=score(raw,M,g,'alignedPrior'),mesh=score(raw,M,g,'world'),shell=raw['surfaceVoxels'],filled=raw['sealedInteriorVoxels'],components=raw['components']))
    # Explicit user pin, separately marked assisted; no keys are handed to the unassisted runs.
    pins={'leftKnee':M[57,:3,3].tolist()};assisted=fit(tri,tpl,48,pins,align_trunk=True)
    assert next(n for n in assisted['nodes'] if n['id']=='leftKnee')['world']==pins['leftKnee']
    (out/'rig-candidates.json').write_text(json.dumps(dict(template=tpl,candidates=fits,assisted=assisted),indent=2)+'\n')
    # Mesh XY and ZY projections compare estimated dots (cyan) to independent source transforms (orange rings).
    im=Image.new('RGB',(760,414),'#12232f');d=ImageDraw.Draw(im)
    for col,ax in enumerate([0,2]):
        lo,hi=np.array(fits[-1]['worldBounds']);k=min(310/(hi[ax]-lo[ax]),348/(hi[1]-lo[1]))
        def proj(pt):return (col*380+190+k*(pt[ax]-(hi[ax]+lo[ax])/2),20+k*(hi[1]-pt[1]))
        for face in tri:d.polygon([proj(x) for x in face],fill='#415864')
        nodes={n['id']:n for n in fits[-1]['nodes']}
        for n in nodes.values():
            if n['parent']:d.line([proj(nodes[n['parent']]['world']),proj(n['world'])],fill='#5acaaf',width=2)
            x,y=proj(n['world']);d.ellipse((x-2,y-2,x+2,y+2),fill='#90f4cb')
        for _,_,_,i in SPEC:
            x,y=proj(M[i,:3,3]);d.ellipse((x-5,y-5,x+5,y+5),outline='#f5ac58',width=2)
        d.text((col*380+20,383),('Front' if ax==0 else 'Side')+' | cyan: mesh proposal; amber: authored joint',fill='white')
    im.save(out/'overlay.webp',lossless=True)
    result=dict(assetSHA256=robot.SHA,meshTriangles=len(tri),joints=len(SPEC),input='triangle positions + a declared template with anatomical proportions; no joint/weight inputs in unassisted solver; same-rig authored prior, NOT blind or ML',unassisted=results,assisted=score(assisted,M,g,'world'),pinned=list(pins))
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True);p.add_argument('--out',required=True);a=p.parse_args();r=run(a.asset,a.out);print([(row['resolution'],row['decision'],row['prior']['namedCorrect'],row['mesh']['namedCorrect'],row['mesh']['directedSpatialEdgeF1']) for row in r['unassisted']])
