"""Bifurcated solid, six-connected x/y/z geodesics, resolution sensitivity and posed 8-bone output."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.volumetric_binding import *
from tools.planar_binding import raster_mesh


def case(res):
    # Two adjacent limbs communicate only through an authored upper bridge. Toggling z thickness
    # changes connectivity; this is a genuine 3D occupancy example, not a flat surface graph.
    dx=1/res
    xs=np.arange(-res*3,res*3+1)*dx;ys=np.arange(0,8*res+1)*dx;zs=np.arange(-res*2,res*2+1)*dx
    x,y,z=np.meshgrid(xs,ys,zs,indexing='ij')
    limbs=((abs(x)-1.5)**2+(z+.45)**2<=.90**2)&(y<=7)
    back=(abs(x)<=1.6)&(y>=6.4)&(y<=7.4)&(z>=-.7)&(z<=.75)
    vol=limbs|back;coord,g=voxel_graph(vol,[dx]*3);world=np.stack([xs[coord[:,0]],ys[coord[:,1]],zs[coord[:,2]]],1)
    # Four independently actuated sections per limb. Fixed seed at each nearest occupied centre.
    anchors=np.array([[side*1.5,yy,-.45] for side in (-1,1) for yy in (.25,2.6,4.7,6.5)])
    groups=[[np.argmin(np.linalg.norm(world-a,axis=1))] for a in anchors]
    d=segment_distances(world,np.stack([anchors-[0,.3,0],anchors+[0,.3,0]],1))
    spatial=inverse_weights(d);topo=graph_weights(g,groups)
    # Use same pose palette for every resolution/weight mode; compare error in original units.
    transforms=[]
    for b,a in enumerate(anchors):
        ang=np.deg2rad((-1 if b<4 else 1)*(8+b*7));c,s=np.cos(ang),np.sin(ang)
        R=np.array([[c,-s,0],[s,c,0],[0,0,1.]])
        transforms.append((world-a)@R.T+a+[0,0,.13*b])
    sample=np.stack(transforms,axis=1);rest=np.tile(world[:,None,:],(1,8,1))
    pred=lambda w,sample:np.einsum('ij,ijd->id',w,sample)
    tip=(world[:,1]<3)&(world[:,0]<0);stats={}
    for name,w in [('segment',spatial),('voxel',topo)]:
        full=pred(w,sample);rows=[]
        for n in [2,4,8]:
            ids,bytes_,cut,lost=pack(w,n);err=np.linalg.norm(full-pred(cut,sample),axis=1)
            rows.append({'influences':n,'maxPosError':float(err.max()),'p95PosError':float(np.percentile(err,95)),
                         'lostMassP95':float(np.percentile(lost,95)),'integerTotals':[int(bytes_.sum(1).min()),int(bytes_.sum(1).max())],
                         'maxRestError':float(np.max(np.abs(pred(cut,rest)-world)))})
        stats[name]={'oppositeLimbMeanLowerLeft':float(w[tip,4:].sum(1).mean()),'pose':rows}
    return {'resolutionSamplesPerUnit':res,'voxels':len(world),'dimensions':vol.shape,'metrics':stats},(world,topo,spatial)


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);rows=[]
    for res in [2,4]:
        row,data=case(res);rows.append(row)
    world,weights,euclidean=data
    m=raster_mesh(np.ones((3,4),bool));ids=[[i] for i in [0,4,8,12,16]]
    mstats={}
    for method in ['graph','heat','bbw']:
        v=mesh_fields(m,ids,method);fixed=list(np.concatenate(ids))
        mstats[method]={'vertices':len(v),'handles':len(ids),'maxPartitionError':float(abs(v.sum(1)-1).max()),
                       'min':float(v.min()),'max':float(v.max()),'maxHandleError':float(abs(v[fixed]-np.eye(len(ids))).max())}
    # Each panel is an actual z-slice, not the sum of all layers.
    im=Image.new('RGB',(620,310),'#101827');d=ImageDraw.Draw(im)
    for col,w in enumerate([euclidean,weights]):
        for pt,weight in zip(world,w):
            x,y,z=pt
            if abs(z+.5)>1e-8:continue
            X=50+col*310+(x+2.5)*41;Y=270-y*31;v=weight[4:].sum()
            d.rectangle((X-4,Y-3,X+4,Y+3),fill=(int(47+185*v),int(177-99*v),int(199-111*v)))
        d.text((30+col*310,18),['Euclidean: inverse segment distance','Volume: 6-connected geodesic'][col],fill='white')
    im.save(out/'slice.png')
    # Versioned portable weights: uint8 joint IDs, UNORM8 weights, little-endian row count.
    import struct
    idx,q,_,_=pack(weights,8)
    (out/'weights.bin').write_bytes(b'AWGT'+struct.pack('<III',1,len(q),8)+np.stack([idx,q],axis=2).astype('u1').tobytes())
    spec={'scope':'original authored occupied solid; not an automatic non-watertight scan repair','rows':rows,'planarMultiHandle':mstats,
          'palette':'8 rigid transformations evaluated per volume sample; all errors are object-space length units',
          'weightsBin':'AWGT + little-endian u32(version,rowCount,width); per row width*(u8 joint,u8 weight)'}
    (out/'report.json').write_text(json.dumps(spec,indent=2)+'\n')
    return spec


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);run(p.parse_args().out)
