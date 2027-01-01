"""Source-runtime uniform controls; known-forward ground truth and independent local optimizer for signed scales."""
import argparse,json,math,subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.optimize import least_squares
ROOT=Path(__file__).resolve().parents[1]
def rot(t):
    c,s=math.cos(t),math.sin(t);return np.array([[c,-s],[s,c]])
def forward(row,angle):
    a,b,c,d,x,y=row['parent'];P=np.array([[a,c],[b,d]]);origin=np.array([x,y])+P@row['root']
    upper=P@rot(angle[0])@np.diag(row['scale'])
    joint=origin+upper@np.array([row['a'],0.])
    return joint,joint+upper@rot(angle[1])@np.array([row['b'],0.])
def run(native,core,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);rng=np.random.default_rng(65521)
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/'control.json';subprocess.run(['node',str(ROOT/'tools/dragonbones-ik-oracle.mjs'),str(core),str(path)],check=True)
        official=json.loads(path.read_bytes());db=official['rows']
        def call(rows):
            path.write_text(json.dumps(rows));return json.loads(subprocess.check_output([str(native),str(path)]))
        for r in db:r['side']=(1 if r['bend'] else -1)*(-1 if r['mirrored'] else 1)
        source=call(db)
        sourceMax=max(np.linalg.norm(np.array(r[k])-v[k])for r,v in zip(db,source)for k in ('joint','tip'))
        rows=[]
        for i in range(240):
            parent=rot(rng.uniform(-3,3))@np.array([[rng.uniform(.3,2.5)*(-1 if i%3==0 else 1),rng.uniform(-.6,.6)],[0,rng.uniform(.4,2)]])
            sx,sy=rng.uniform(.25,2.5,2);sx*=(-1 if i%4==0 else 1);sy*=(-1 if i%5==0 else 1)
            origin=rng.uniform(-4,4,2);previous=rng.uniform(-2.8,2.8,2)
            r=dict(parent=[*parent[:,0],*parent[:,1],*origin],root=rng.uniform(-2,2,2).tolist(),a=rng.uniform(.25,6),b=rng.uniform(.4,7),scale=[sx,sy],side=1 if np.linalg.det(parent)*sx*sy*math.sin(previous[1])>0 else -1)
            _,goal=forward(r,previous);r['target']=goal.tolist();r['previousShoulder']=previous[0]+.02;r['previousElbow']=previous[1]-.02
            rows.append(r)
        vals=call(rows);err=0;maxOpt=0;oldErr=[];multi=0
        for i,(r,v) in enumerate(zip(rows,vals)):
            joint,tip=forward(r,v['angles']);goal=np.array(r['target'])
            err=max(err,np.linalg.norm(tip-goal),np.linalg.norm(joint-v['joint']),np.linalg.norm(tip-v['tip']));multi+=v['branchCount']>1
            if not v['reachable'] or np.linalg.norm(tip-goal)>1e-6:raise ValueError(('missing reachable target',i))
            # A common-parent circular solver can give a mathematically valid arm with the WRONG local rotations.
            # Model that explicitly by assuming both upper axes take sx, then evaluate returned angles on true geometry.
            if i<24:
                # Independent normalized FK least-squares, from a perturbed prior, not initialized by our solver.
                fit=least_squares(lambda q:forward(r,q)[1]-goal,x0=[r['previousShoulder']+.08,r['previousElbow']-.08],gtol=1e-13,ftol=1e-13,xtol=1e-13,max_nfev=160)
                maxOpt=max(maxOpt,np.linalg.norm(fit.fun));old={**r,'scale':[r['scale'][0]]*2};guess=call([old])[0]['angles'];oldErr.append(float(np.linalg.norm(forward(r,guess)[1]-goal)))
        base=dict(parent=[1,0,0,1,0,0],root=[0,0],a=3,b=4,scale=[.5,2],target=[7.8,0],side=1)
        amb=[{**base,'previousElbow':q,'previousShoulder':s} for q,s in ((1,-1.3),(2,-1.65))]
        extra=call(amb+[{**base,'target':[10,0]},{**base,'target':[0,0]},{**base,'a':4,'b':4,'target':[0,0],'previousShoulder':.74}])
        if not all(x['branchCount']==2 for x in extra[:2]) or abs(extra[0]['angles'][1]-extra[1]['angles'][1])<.1:raise ValueError(('two-sheet continuity lost',extra[:2]))
        if extra[2]['reachable'] or extra[3]['reachable'] or not extra[4]['reachable'] or extra[4]['angles'][0]!=.74:raise ValueError(('radial cap, hole or folded singularity',extra[2:]))
        rejected=[]
        for name,patch in [('zero upper length',{'a':0}),('zero lower length',{'b':0}),('singular upper y',{'scale':[1,0]}),('singular parent',{'parent':[1,1,2,2,0,0]})]:
            path.write_text(json.dumps([{**base,**patch}]));rc=subprocess.run([str(native),str(path)],capture_output=True);assert rc.returncode!=0;rejected.append([name,rc.stderr.decode().strip()])
    if err>1e-6 or sourceMax>1e-6 or multi<1:raise ValueError('oracle mismatch')
    summary=dict(source=official['source'],sourceUniformRows=len(db),officialMaxPointError=float(sourceMax),fkRows=len(rows),maxForwardOrEndpointError=float(err),twoAdmissibleElbows=multi,scipyProblems=24,scipyMaxTargetResidual=float(maxOpt),wrongCircularMedianResidual=float(np.median(oldErr)),wrongCircularMaximum=float(max(oldErr)),rejected=rejected,ambiguity=extra,seed=65521,model='two planar links, signed anisotropic upper scale, invertible affine parent; CPU. Outside radius, choose nearest LOCAL radial shell and report WORLD residual, not a world-optimal projection under arbitrary shear.')
    (out/'report.json').write_text(json.dumps(summary,indent=2)+'\n')
    (out/'samples.json').write_text(json.dumps(dict(official=db,nativeUniform=source,signedScaleInputs=rows,signedScaleSolutions=vals),separators=(',',':'))+'\n')
    pic=Image.new('RGB',(700,310),'#18232a');dr=ImageDraw.Draw(pic)
    for ix,(r,x) in enumerate(zip(amb,extra)):
        def xy(pt):return (ix*350+45+float(pt[0])*32,145-float(pt[1])*32)
        j=xy(x['joint']);tip=xy(x['tip']);t=xy(r['target']);dr.line([xy([0,0]),j,tip],fill='#85d5cc',width=5)
        dr.ellipse([j[0]-4,j[1]-4,j[0]+4,j[1]+4],fill='#f5cb7e');dr.ellipse([t[0]-7,t[1]-7,t[0]+7,t[1]+7],outline='white')
        dr.text((ix*350+25,248),f"same target / previous pose {ix+1}",fill='white');dr.text((ix*350+25,266),f"elbow {x['angles'][1]:.3f} rad / {x['branchCount']} roots",fill='#a7cfcc')
    pic.save(out/'branch-choice.webp',lossless=True);return summary
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--native',type=Path,required=True);p.add_argument('--core',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();print(json.dumps(run(a.native.resolve(),a.core.resolve(),a.out),indent=2))
