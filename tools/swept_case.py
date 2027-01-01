"""Reproduce T03 tunnelling and verify against independent GEOS polygon intersections."""
import argparse,json
from pathlib import Path
import numpy as np
import shapely
from PIL import Image,ImageDraw
from tools.planar_binding import Mesh
from tools.planar_deform import safeguard,surface,path_min_area_ratio
from tools.swept_faces import swept
from tools.simple_cage import weights,apply


def area(mesh,target,t):
    t=np.asarray(t).reshape(-1)
    pts=mesh.points+(target-mesh.points)*t[:,None,None]
    return shapely.area(shapely.intersection(shapely.polygons(pts[:,mesh.faces[0]]),shapely.polygons(pts[:,mesh.faces[1]])))


def sample(x=4,w=.16,y=0.):
    tri=np.array([[0.,0.],[w,0.],[0.,w]])
    return Mesh(np.r_[tri,tri+[x,y]],np.array([[0,1,2],[3,4,5]]))


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=[];thumbs=[]
    for name,mesh,dl,dr in [
        ('crossing-arms',sample(),[11,0],[-1,0]),('between-128-frames',sample(5.013,.025),[160,0],[0,0]),
        ('grazes-shared-line',sample(4,.16,.16),[11,0],[-1,0]),('never-crosses',sample(4,.16,.3),[11,0],[-1,0])]:
        target=mesh.points.copy();target[:3]+=dl;target[3:]+=dr
        before=surface(mesh,target);g=swept(mesh,target);hit=g['firstPositiveInterval'];accepted,after=safeguard(mesh,target,[0,3])
        sampled=area(mesh,target,np.linspace(0,1,128))
        w=area(mesh,target,[hit['witness']])[0] if hit else None
        if hit and w<=0:raise ValueError('reported witness not confirmed by GEOS')
        if swept(mesh,accepted)['firstPositiveInterval'] is not None:raise ValueError('returned crossing')
        _,layers=safeguard(mesh,target,[0,3],face_layers=[2,3])
        rows.append(dict(case=name,start=mesh.points.tolist(),end=target.tolist(),previousEndpointGateWouldAccept=not before['nonpositiveFaces'] and not before['overlapPairs'] and path_min_area_ratio(mesh,target)>1e-10,oldEndpointOverlap=before['overlapPairs'],equal128FrameIntersections=int((sampled>1e-14).sum()),firstInterval=hit,independentAreaAtWitness=w,returnedStep=after['step'],requestedAnchorResidual=after['anchorResidualPx'],differentLayerStep=layers['step']))
        if name=='crossing-arms':
            for t in [0,after['step'],hit['from'],hit['witness'],.6,1]:thumbs.append((t,mesh.points+(target-mesh.points)*t))
    rng=np.random.default_rng(5013);count=positive=negative=dense_confirm=0;worst=0.;tgrid=np.linspace(0,1,513)
    for case in range(112):
        tri=np.array([[0.,0.],[1.2,0.],[.12,.52]])
        p=np.r_[tri,tri+[rng.uniform(2,4),rng.uniform(-1.2,1.2)]];m=Mesh(p,np.array([[0,1,2],[3,4,5]]))
        q=p.copy()
        for idx in [slice(0,3),slice(3,6)]:
            shift=rng.uniform([-1.5,-1.3],[3.,1.3],size=2) if case%2 else np.array([1.7 if idx.start==0 else -1.7, -.5*(p[idx,1].mean()-.2)]);center=p[idx].mean(0);ang=rng.uniform(-1.2,1.2);A=np.array([[np.cos(ang),-np.sin(ang)],[np.sin(ang),np.cos(ang)]])@np.diag(rng.uniform(.45,1.7,2));q[idx]=(p[idx]-center)@A+center+shift
        if path_min_area_ratio(m,q)<1e-5:raise ValueError('unexpected inversion')
        hit=swept(m,q)['firstPositiveInterval'];v=area(m,q,tgrid);has=bool((v>1e-10).any());count+=1
        if hit:
            positive+=1;w=area(m,q,[hit['witness']])[0]
            if w<=0:raise ValueError('false positive against independent witness')
            dense_confirm+=int(has)
        else:
            negative+=1;worst=max(worst,float(v.max()))
            if has:raise ValueError('missed independent positive-area overlap')
    im=Image.new('RGB',(640,320),'#15212b');d=ImageDraw.Draw(im)
    for i,(t,p) in enumerate(thumbs):
        x,y=(i%2)*320+8,(i//2)*104+8;d.text((x,y),f't={t:.4f}  '+('accepted' if i==1 else 'requested linear path'),fill='white')
        # Common scale; enlarged inset intentionally not used to prove area.
        for j,col in ((0,'#ffad6d'),(1,'#66ded5')):
            P=p[j*3:j*3+3].copy();P[:,0]=P[:,0]*25+x;P[:,1]=P[:,1]*190+y+54;d.polygon([tuple(v) for v in P],fill=col,outline='white')
    im.save(out/'timeline.webp',lossless=True)
    cage=np.array([[0.,0.],[4,0],[4,4],[3,4],[3,1],[1,1],[1,4],[0,4]])
    probes=np.array([[.5,3.5],[3.5,3.5],[2,.5],[.5,1.5],[1,2],[3,1]])
    mat=np.array([[1.25,.3],[-.15,.8]]);target=cage@mat+[7,-3];bind=weights(probes,cage)
    e=float(np.max(np.abs(apply(bind,cage,target)-(probes@mat+[7,-3]))))
    clamped=np.maximum(0,bind);clamped/=clamped.sum(axis=1,keepdims=True)
    wrong=float(np.max(np.abs(clamped@target-(probes@mat+[7,-3]))))
    if e>1e-10 or wrong<.01:raise ValueError('signed concave MVC control failed')
    r=dict(concaveCage={'points':6,'minWeight':float(bind.min()),'affineMaxAbs':e,'wrongClampedMaxAbs':wrong},domain='linear per-vertex planar steps, positive orientation and authored integer layers; checks positive area not isolated tangencies, no 3D or exact arithmetic claim',cases=rows,seed=5013,independent={'engine':'GEOS via Shapely '+shapely.__version__,'randomPairs':count,'certifiedPositive':positive,'positiveAlsoFoundAt513UniformTimes':dense_confirm,'certifiedNegative':negative,'maximumSampledNegativeArea':worst})
    (out/'report.json').write_text(json.dumps(r,indent=2)+'\n');return r
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);r=run(p.parse_args().out);print(r['independent'])
