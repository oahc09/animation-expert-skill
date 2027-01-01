"""3-D occupied-grid BBW on both genuine model hand meshes; authored weights only score the result."""
import argparse,json,struct
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.robot_raster import RobotRaster
from tools.robot_motion import SHA
from tools.real_skin_case import hand
from tools.volume_skin import fit_volume
from tools.volumetric_binding import pack

def run(asset,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);r=RobotRaster(Path(asset));rows=[];panels=[];blob=bytearray()
    for node,name in ((73,'left'),(72,'right')):
        p,faces,ids,segs,auth,inv=hand(r,node);q=np.c_[p,np.ones(len(p))]
        animated=np.array([np.einsum('jkl,vl->vjk',(r.mm[c][f,ids]@inv)[:,:3],q)for c in ['ThumbsUp','Wave','Punch','Dance'] for f in np.linspace(0,len(r.seq[c][0])-1,5,dtype=int)])
        pose=lambda w:np.einsum('vj,fvjk->fvk',w,animated)
        target=pose(auth);rest=np.einsum('jkl,vl->vjk',(np.linalg.inv(inv)@inv)[:,:3],q)
        for res in (24,40):
            ws,info=fit_volume(p,faces,segs,res,bounded=True);methods={}
            for k in ('heat','voxelBbw'):
                w=ws[k];pts=pose(w);err=np.linalg.norm(pts-target,axis=2);packed=[]
                for influences in (2,4,8):
                    idx,u8,wPacked,lost=pack(w,influences);error=np.linalg.norm(pose(wPacked)-pts,axis=2);assert np.all(u8.sum(1)==255)
                    packed.append(dict(influences=influences,maxLoss=float(error.max()),p95Loss=float(np.percentile(error,95)),maxBindError=float(np.max(abs(np.einsum('vj,vjk->vk',wPacked,rest)-p))),p95MissingMass=float(np.percentile(lost,95))))
                    if k=='voxelBbw' and res==40 and influences==8:blob.extend(struct.pack('<III',node,len(p),influences)+np.stack((np.array(ids)[idx],u8),axis=2).astype('u1').tobytes())
                methods[k]=dict(authoredDominantAgreement=float(np.mean(auth.argmax(1)==w.argmax(1))),authoredP95=float(np.percentile(err,95)),authoredMax=float(err.max()),packed=packed)
                if res==40:panels.append((name+' / '+k,pts[13],faces,err[13]))
            rows.append(dict(hand=name,resolution=res,n=info['voxels'],sealed=info['sealed'],vertices=len(p),triangles=len(faces),bones=len(ids),solver=info['boundedBiharmonic'],methods=methods))
    im=Image.new('RGB',(880,255),'#14202a');d=ImageDraw.Draw(im)
    for i,(title,vs,faces,err) in enumerate(panels):
        xy=np.c_[vs[:,0]+.32*vs[:,2],-vs[:,1]+.24*vs[:,2]];size=xy.max(0)-xy.min(0);xy=(xy-(xy.max(0)+xy.min(0))*.5)*min(195/size[0],180/size[1])+[220*i+110,118]
        for f in faces[np.argsort(vs[faces,2].mean(1))]:
            v=float(min(1,err[f].mean()/.25));d.polygon([tuple(a)for a in xy[f]],fill=(int(35+215*v),int(194-107*v),int(190-116*v)))
        d.text((i*220+12,232),title,fill='white')
    im.save(out/'weights.webp',lossless=True);(out/'weights.bin').write_bytes(b'RBW1'+struct.pack('<I',2)+blob)
    info=dict(assetSHA256=SHA,gate='3D uniform occupied-voxel biharmonic energy, simultaneous simplex and fixed bone seeds; skin affines from unweighted geometry+provided skeleton; original skin used only to score 20 frames per side; no tetrahedral FEM/garment/physical-device claim',rows=rows)
    (out/'report.json').write_text(json.dumps(info,indent=2)+'\n');return info
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',type=Path,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args();d=run(args.asset,args.out)
    for r in d['rows']:print(r['hand'],r['resolution'],r['solver']['iterations'],r['solver']['projectedKKT'],[(k,x['authoredP95'])for k,x in r['methods'].items()])
