"""Fit weights to two real multi-influence hand meshes; authored skin weights are held out of fitting."""
import argparse,json,struct
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.robot_raster import RobotRaster
from tools.robot_motion import SHA
from tools.volume_skin import fit_volume
from tools.volumetric_binding import pack

def hand(rr,n):
    chunks=[a for a in rr.pr if a[0]==n];p=np.concatenate([z[1] for z in chunks]);faces=np.concatenate([z[2]+sum(len(b[1]) for b in chunks[:i]) for i,z in enumerate(chunks)])
    j,inv,_,_=chunks[0][4];root=19 if n==73 else 39
    nodes=[];stack=[root]
    while stack:
        a=stack.pop(0);stack.extend(rr.g['nodes'][a].get('children',[]))
        if a in j:nodes.append(a)
    poses=np.array([np.linalg.inv(inv[j.index(a)]) for a in nodes]);segs=[]
    for a,B in zip(nodes,poses):
        child=rr.g['nodes'][a]['children'][0];end=(B@np.r_[rr.g['nodes'][child].get('translation',[0]*3),1])[:3]
        segs.append([B[:3,3],end])
    gt=np.zeros((len(p),len(nodes)));offset=0
    for _,part,_,_,sk,_,_ in chunks:
        jj,ii,ix,w=sk;np.testing.assert_allclose(ii,inv);assert jj==j
        for c in range(w.shape[1]):
            valid=w[:,c]>0;live=np.array(jj)[ix[valid,c]];col=[nodes.index(b) for b in live]
            np.add.at(gt,(offset+np.where(valid)[0],col),w[valid,c])
        offset+=len(part)
    return p,faces,nodes,np.asarray(segs),gt,inv[[j.index(a) for a in nodes]]
def run(asset,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);rr=RobotRaster(Path(asset));data=[];overlays=[];bins=bytearray();panels=[]
    for side,n in [('L',73),('R',72)]:
        p,faces,ids,s,original,inv=hand(rr,n);rest=np.linalg.inv(inv)@inv
        q=np.c_[p,np.ones(len(p))];samples=[]
        for clip in ['ThumbsUp','Wave','Punch','Dance']:
            for f in np.linspace(0,len(rr.seq[clip][0])-1,5,dtype=int):
                M=rr.mm[clip][f,ids]@inv
                samples.append(np.einsum('jkl,vl->vjk',M[:,:3],q))
        samples=np.array(samples);predict=lambda W:np.einsum('vj,fvjk->fvk',W,samples)
        gt=predict(original);orig_mass=np.sum(original>1e-6,axis=1)
        diag=float(np.linalg.norm(p.max(0)-p.min(0)))
        for res in [24,40]:
            ws,volume=fit_volume(p,faces,s,res)
            row=dict(hand=side,resolution=res,vertices=len(p),triangles=len(faces),boneIds=ids,authoredInfluencesHistogram=np.bincount(orig_mass,minlength=5).tolist(),volume=volume,methods={})
            for name,W in dict(authored=original,**ws).items():
                full=predict(W);deviation=np.linalg.norm(full-gt,axis=2);posed=[]
                for k in [2,4,8]:
                    idx,u8,cut,lost=pack(W,k);encoded=predict(cut);drop=np.linalg.norm(encoded-full,axis=2)
                    bind=np.einsum('vj,jkl,vl->vk',cut,rest[:,:3],q)
                    if u8.sum(1).min()!=255 or u8.sum(1).max()!=255:raise ArithmeticError('invalid UNORM8 row')
                    posed.append(dict(k=k,max=float(drop.max()),p95=float(np.percentile(drop,95)),restMaxDiag=float(np.linalg.norm(bind-p,axis=1).max()/diag),lostMassP95=float(np.percentile(lost,95)),worstVertex=int(np.unravel_index(drop.argmax(),drop.shape)[1])))
                    if k==8 and name=='heat' and res==40:
                        b=(np.stack([np.array(ids)[idx],u8],axis=2)).astype('u1');bins.extend(struct.pack('<III',n,len(p),k)+b.tobytes())
                dom=(original.argmax(1)==W.argmax(1)).mean()
                row['methods'][name]=dict(authoredDominantAgreement=float(dom),unpackedAuthoredPositionP95=float(np.percentile(deviation,95)),unpackedAuthoredPositionMax=float(deviation.max()),packed=posed)
                if name!='authored' and res==40:panels.append((side+' '+name,full[13],faces,deviation[13]))
            data.append(row)
    im=Image.new('RGB',(750,490),'#12232f');d=ImageDraw.Draw(im)
    for i,(name,pts,faces,error) in enumerate(panels):
        x,y=250*(i%3),245*(i//3);P=np.stack([pts[:,0]+.32*pts[:,2],-pts[:,1]+.24*pts[:,2]],axis=1);lo,hi=P.min(0),P.max(0);P=(P-(lo+hi)/2)*min(200/max(hi[0]-lo[0],.001),184/max(hi[1]-lo[1],.001))+[x+125,y+116]
        for t in faces[np.argsort(pts[faces,2].mean(1))]:
            v=float(min(1,error[t].mean()/.25));d.polygon([tuple(xy) for xy in P[t]],fill=(int(35+215*v),int(194-107*v),int(190-116*v)))
        d.text((x+12,y+224),name+' | frame 4/5 of Punch',fill='white')
    im.save(out/'heatmap.webp',lossless=True)
    (out/'weights.bin').write_bytes(b'RWS1'+struct.pack('<I',2)+bins)
    report=dict(assetSHA256=SHA,rawWeightDiagnostics=rr.weightStats,framesPerMethodPerHand=len(samples),clips=['ThumbsUp','Wave','Punch','Dance'],policy='Given public hand subtree, bind matrices and unweighted geometry. Original weights are held out until assessment. CPU LBS; world-unit errors. Heatmap at frame index 13: 4/5 of Punch; teal = 0, orange >=0.25. No GPU/device sign-off.',rows=data)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':
    cmd=argparse.ArgumentParser();cmd.add_argument('--asset',required=True);cmd.add_argument('--out',required=True);a=cmd.parse_args();print([(r['hand'],r['resolution'],[(k,round(v['unpackedAuthoredPositionP95'],5)) for k,v in r['methods'].items()]) for r in run(a.asset,a.out)['rows']])
