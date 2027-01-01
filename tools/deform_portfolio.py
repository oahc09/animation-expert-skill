"""Compare six independent planar solvers on an original bent scarf with the same four handles."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from tools.planar_binding import raster_mesh,Mesh
from tools.planar_deform import mls,mvc,laplacian_edit,surface,safeguard


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    mesh=raster_mesh(np.ones((3,9),bool));p=mesh.points*10;mesh=Mesh(p,mesh.faces)
    cage=np.array([[0,0],[90,0],[90,30],[0,30]],float)
    h=np.array([np.flatnonzero(np.all(p==x,axis=1))[0] for x in cage])
    rows=[];im=Image.new('RGB',(686,378),'#141c2a');draw=ImageDraw.Draw(im)
    for j,dy in enumerate([12,32,62]):
        target=cage.copy();target[2]+=[-12,-dy];target[1]+=[-4,-dy*.55]
        seed=p.copy();seed[h]=target
        methods={k:mls(p,cage,target,k) for k in ('affine','similarity','rigid')}
        methods.update(mvc=mvc(p,cage,target),laplacian=laplacian_edit(mesh,h,target),arap=mesh.arap(seed,h))
        for col,(mode,proposal) in enumerate(methods.items()):
            v,guard=safeguard(mesh,proposal,h)
            metrics=mesh.metrics(v,[i for i in range(len(p)) if p[i,0]==0])
            rows.append(dict(method=mode,cornerDragPx=dy,edgeStrainP95=metrics['edgeStrainP95'],**guard))
            off=np.array([6+114*col,82+123*j])
            for face in mesh.faces:draw.polygon([tuple(b) for b in v[face]+off],fill='#99cabb',outline='#315565')
            for v0 in target+off:draw.ellipse((v0[0]-1.5,v0[1]-1.5,v0[0]+1.5,v0[1]+1.5),fill='#f49161')
            draw.text((off[0],8+123*j),mode+' '+str(dy),fill='#e7eef7');draw.text((off[0],22+123*j),'step %.3g'%guard['step'],fill='#edbd91')
    # Two disconnected, individually positive faces can still lie over one another.
    split=Mesh([[0,0],[2,0],[0,2],[4,0],[6,0],[4,2]],np.array([[0,1,2],[3,4,5]]))
    bad=split.points.copy();bad[3:]-=[4,0]
    _,cross=safeguard(split,bad,[3,4,5])
    im.save(out/'methods.png')
    doc={'units':'original authored pixels','inputs':'same rectangular scarf mesh and four exact corner targets for every solver',
         'rows':rows,'positiveFaceOverlapControl':cross,'limitations':['positive-area inter-face overlap checked along linear planar steps; not 3D/curved or exact arithmetic',
         'this six-way portfolio uses convex rest cage; signed simple concave cages have a separate test; not a general SLIM implementation','orange targets are requested, not claimed achieved if step < 1']}
    (out/'report.json').write_text(json.dumps(doc,indent=2,allow_nan=False)+'\n')
    return doc


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);run(p.parse_args().out)
