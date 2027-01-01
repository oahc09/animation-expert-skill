"""Known-radius ribbon vs three-bone LBS. Nine authored corrective keys, disjoint pose holdouts."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.pose_correctives import bake,apply,rotate
from tools.planar_binding import Mesh,oriented
from tools.planar_deform import safeguard

def ribbon():
    xs=np.linspace(0,100,21);ys=np.array([-4.,0,4.]);p=np.array([(x,y) for x in xs for y in ys]);f=[]
    for i in range(20):
        for j in range(2):
            n=i*3+j;f.extend(([n,n+3,n+4],[n,n+4,n+1]))
    return Mesh(p,np.array(f))
def poses(p,a,b):
    x,h=p.T;A,B=np.radians([a,b]);f=np.clip((x-20)/25,0,1);g=np.clip((x-55)/25,0,1)
    w=np.stack((1-f,f-g,g),axis=1);ang=np.array([0,A,A+B]);tr=np.zeros((3,2));rot=lambda q,t:rotate(q,np.full(len(q),t))
    tr[1]=np.array([32,0])-rot(np.array([[32,0]]),A)[0];pivot=rot(np.array([[68,0]]),A)[0]+tr[1]
    tr[2]=pivot-rot(np.array([[68,0]]),A+B)[0]
    def skin(pts):return sum(w[:,i:i+1]*(rot(pts,t)+tr[i]) for i,t in enumerate(ang))
    before=skin(p);frame=w@ang
    # Independent analytic art direction: protect cross-section thickness, not the LBS collapsed normal.
    # Curved centre can stay exactly where authored; oriented top/bottom offsets keep the cross-section radius.
    target=skin(np.c_[x,np.zeros(len(x))])+rotate(np.c_[np.zeros(len(x)),h],frame)
    return before,target,frame

def material(p,faces):
    im=Image.new('L',(208,140),0);d=ImageDraw.Draw(im)
    for i,f in enumerate(faces):d.polygon([tuple(t) for t in p[f]+[37,68]],fill=[1,2][(i//2)%2])
    return np.asarray(im)
def run(out):
    if out.exists():raise FileExistsError(out)
    out.mkdir(parents=True);mesh=ribbon();points=mesh.points;faces=mesh.faces
    x=[-60,0,60];y=[-70,0,70];train={(a,b):poses(points,a,b) for a in x for b in y}
    naive=bake(x,y,train,tolerance=.022);table=bake(x,y,train,tolerance=.022,coordinates='bend-deficit-degrees');(out/'table.json').write_text(json.dumps(table,separators=(',',':'))+'\n')
    table=json.loads((out/'table.json').read_text());training=[];rms=lambda p:float(np.sqrt(np.mean(np.sum(p*p,axis=-1))))
    for (a,b),(raw,target,r) in train.items():
        actual,_=apply(table,(a,b),raw,r);training.append(dict(angles=[a,b],maxPixelError=float(np.linalg.norm(actual-target,axis=1).max())))
    shortlist=[];rows=[]
    for a,b in [(a,b) for a in [-45,-25,25,45] for b in [-50,-30,30,50]]+[(0,33),(31,0)]:
        raw,target,r=poses(points,a,b);fixed,status=apply(table,(a,b),raw,r)
        if status!='APPLIED':raise AssertionError('missing in-range correction')
        # Three whole sections (root, mid, tip) are out of joint overlap and must stay unchanged.
        pins=np.flatnonzero(np.isin(points[:,0],[0,50,100]))
        if not np.array_equal(raw[pins],fixed[pins]):raise AssertionError('pinned skin changed')
        def metrics(v):
            area=oriented(v,faces);base=oriented(points,faces);length=np.linalg.norm(v.reshape(-1,3,2)[:,2]-v.reshape(-1,3,2)[:,0],axis=1)
            edge=lambda verts:np.stack((verts[faces[:,1]]-verts[faces[:,0]],verts[faces[:,2]]-verts[faces[:,0]]),axis=2)
            J=edge(v)@np.linalg.inv(edge(points));sv=np.linalg.svd(J,compute_uv=False);relative=edge(v)@np.linalg.inv(edge(target))
            wrong=np.linalg.svd(relative,compute_uv=False);stretch=np.max(np.abs(wrong-1),axis=1)
            m=material(v,faces);orig=material(target,faces);return dict(maxTargetStrain=float(stretch.max()),p95TargetStrain=float(np.percentile(stretch,95)),maxRestCondition=float((sv[:,0]/sv[:,1]).max()),minSingular=float(sv.min()),vertexRMS=rms(v-target),maxThinSectionLoss=float(np.abs(length/8-1).max()),minAreaRatio=float((area/base).min()),inverted=int((area<=0).sum()),materialDifferingPixels=int(np.count_nonzero(m!=orig)),wrongMaterialOnCommonInterior=int(np.count_nonzero((m>0)&(orig>0)&(m!=orig))))
        linear,_=apply(naive,(a,b),raw,r);s0=metrics(raw);s1=metrics(fixed);slinear=metrics(linear)
        # Correction leg is a linear post-skin edit; check the whole step for these poses, not arbitrary nonlinear joint motion.
        moved=Mesh(raw,faces);accepted,guard=safeguard(moved,fixed,pins)
        if guard['step']!=1 or not np.allclose(accepted,fixed,atol=1e-12,rtol=0):raise AssertionError('folded correction')
        rows.append(dict(angles=[a,b],raw=s0,linearDegrees=slinear,sparse=s1,safeguardStep=guard['step'],pinnedMaxError=0.))
        if (a,b) in [(-45,50),(45,-50),(45,50)]:shortlist.append((a,b,raw,target,fixed))
    raw,target,r=poses(points,95,-15);un,status=apply(table,(95,-15),raw,r)
    if status!='OUTSIDE_AUTHORED_RANGE' or not np.array_equal(un,raw):raise AssertionError('unreviewed extrapolation')
    sheet=Image.new('RGB',(640,375),'#182934');d=ImageDraw.Draw(sheet)
    for i,(a,b,raw,target,fixed) in enumerate(shortlist):
        ext=np.vstack([raw,target,fixed]);mn=ext.min(0);mx=ext.max(0)
        zoom=min(1.65,194/max(1,mx[0]-mn[0]),91/max(1,mx[1]-mn[1]))
        for j,p in enumerate([raw,target,fixed]):
            off=np.array([j*211+7,i*123+20])-mn*zoom
            screen=p*zoom+off
            if screen[:,0].min()<j*211+6 or screen[:,1].min()<i*123+18 or screen[:,1].max()>i*123+113:raise AssertionError('ribbon cannot be cropped')

            for k,f in enumerate(faces):d.polygon(list(map(tuple,screen[f])),fill=['#59c2b5','#eeac57'][(k//2)%2])
            d.text((j*211+7,i*123+2),['LBS','held-out art target','sparse correction'][j]+f' {a},{b}',fill='white')
    sheet.save(out/'ribbon.webp',lossless=True)
    # Pixel differences are easily missed at native resolution. Compare one bend using exact material IDs
    # and retain original-scale metrics above; panels show the same native pixels with nearest enlargement.
    a,b=-45,50;raw,target,r=poses(points,a,b);fixed,_=apply(table,(a,b),raw,r)
    expect=material(target,faces);raw_id=material(raw,faces);fix_id=material(fixed,faces)
    yy,xx=np.where(raw_id!=expect);x0=max(0,int(xx.min())-4);x1=min(expect.shape[1],int(xx.max())+5)
    y0=max(0,int(yy.min())-4);y1=min(expect.shape[0],int(yy.max())+5)
    sheet=Image.new('RGB',((x1-x0)*4*2,(y1-y0)*4+16),'#182934');draw=ImageDraw.Draw(sheet)
    for q,(ids,label) in enumerate(((raw_id,'LBS vs target'),(fix_id,'sparse vs target'))):
        rgb=np.array([[24,41,52],[89,194,181],[238,172,87]],np.uint8)[expect];rgb[ids!=expect]=[255,64,106]
        pic=Image.fromarray(rgb[y0:y1,x0:x1]).resize(((x1-x0)*4,(y1-y0)*4),Image.Resampling.NEAREST)
        sheet.paste(pic,(q*pic.width,16));draw.text((q*pic.width+2,1),label,fill='white')
    sheet.save(out/'difference.webp',lossless=True)
    # A map in material/rest coordinates makes the thin outer edge visible without hiding its location.
    chart=Image.new('RGB',(640,330),'#182934');pen=ImageDraw.Draw(chart);raw,target,r=poses(points,-45,50);fixed,_=apply(table,(-45,50),raw,r)
    for i,(v,label) in enumerate(((raw,'LBS'),(fixed,'corrected'))):
        edge=lambda u:np.stack((u[faces[:,1]]-u[faces[:,0]],u[faces[:,2]]-u[faces[:,0]]),axis=2)
        rel=edge(v)@np.linalg.inv(edge(target));strain=np.max(np.abs(np.linalg.svd(rel,compute_uv=False)-1),axis=1)
        for z,f in enumerate(faces):
            t=np.clip(strain[z]/.12,0,1);c=tuple(np.rint([35+200*t,176-100*t,164-125*t]).astype(int))
            pen.polygon(list(map(tuple,points[f]*4.4+[47,44+i*66])),fill=c)
        pen.text((12,5+i*66),label+' | local strain vs target (green=0, red=12%+)','white')
    vals=[[r[k]['vertexRMS'] for r in rows] for k in ('raw','linearDegrees','sparse')]
    upper=max(float(max(a)) for a in vals);cols=['#f39174','#eec864','#64dbbe']
    for i,(label,vv,c) in enumerate(zip(('LBS','degree-linear','bend-deficit'),vals,cols)):
        line=[(42+j*33,293-round(v/upper*105)) for j,v in enumerate(vv)];pen.line(line,fill=c,width=2)
        for qx,qy in line:pen.ellipse((qx-2,qy-2,qx+2,qy+2),fill=c)
        pen.text((42+180*i,166),label,c)
    pen.text((12,143),'18 withheld angle pairs | vertex RMS in authored pixels | common scale','white')
    pen.text((8,182),f'{upper:.2f}','white');pen.text((12,285),'0','white');pen.text((40,306),'first holdout                               ->                            last holdout','white')
    chart.save(out/'strain-and-error.webp',lossless=True)
    result={'fixture':'original analytic two-hinge 2D ribbon; no trained model or third-party artist score','vertices':len(points),'faces':len(faces),'sparseVertices':len(table['indices']),'signedI16Fields':len(x)*len(y)*len(table['indices'])*2,'train':training,'holdout':rows,'outside':status,'scope':'integrity checks on rest surface and post-skin linear corrective step; no general nonlinear joint trajectory/3D/self-collision proof'}
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();d=run(a.out);print(d['sparseVertices'],d['vertices'],sum(r['sparse']['vertexRMS']<r['raw']['vertexRMS'] for r in d['holdout']),len(d['holdout']))
