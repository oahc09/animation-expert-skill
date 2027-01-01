"""Run SK05 end to end against the licensed, pinned RobotExpressive dual hand meshes on actual GLES3."""
import argparse,json
from contextlib import contextmanager,ExitStack
from dataclasses import replace
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.gles_skin_probe import context
from tools.gles_skin3d import Feedback
from tools.real_skin_case import hand
from tools.robot_raster import RobotRaster
from tools.robot_motion import SHA
from tools.skin3d import choose_path,encode,encode_local,full,full_local,palette,scalar
from tools.volume_skin import fit_volume


def stats(v):return dict(max=float(np.max(v)),p95=float(np.percentile(v,95)))


def run(asset,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);rr=RobotRaster(Path(asset));frames=[]
    # Nonuniform, sheared and translated render root. The output is render-root local, not world.
    root=np.array([[1.7,.17,0,2.3],[0,.55,-.1,-1.6],[0,0,-1.1,.75],[0,0,0,1.]])
    with contextmanager(context)(),ExitStack() as stack:
        from OpenGL import GL as g
        programs={}
        for k in (2,4,8):
            for local in (False,True):
                programs[k,local]=q=Feedback(g,k,local);stack.callback(q.close)
        meta={key:g.glGetString(value).decode() for key,value in [('renderer',g.GL_RENDERER),('vendor',g.GL_VENDOR),('api',g.GL_VERSION)]}
        results=[];art=[]
        for side,node in [('L',73),('R',72)]:
            pts,faces,joints,segments,weights,ib=hand(rr,node);density=fit_volume(pts,faces,segments,24)[0]['heat']
            worlds=[(name,int(f),rr.mm[name][f,joints]) for name in ('Wave','Punch','ThumbsUp','Dance') for f in np.linspace(0,len(rr.mm[name])-1,3,dtype=int)]
            for label,W in [('authored',weights),('offline-volumetric-heat',density)]:
                retained=[];neg={}
                for k in (2,4,8):
                    paths={local:encode(pts,W,ib,k,local) for local in (False,True)}
                    maxima=[];cross=[];err=[];permErr=[];num=0;paintErr=None;point=None
                    for i,(clip,frame,world) in enumerate(worlds):
                        exact=full(pts,W,world,ib,root);both=[]
                        for local,s in paths.items():
                            m=palette(s,world,ib,root);gpu=programs[k,local].draw(s,m);cpu=scalar(s,m)
                            if not np.isfinite(gpu).all():raise ValueError('nonfinite feedback')
                            maxima.append(np.linalg.norm(gpu-cpu,axis=1));both.append(gpu);num+=len(gpu)
                            if i==4 and k==4:
                                swap=np.arange(len(m))[::-1];reordered=replace(s,indices=np.argsort(swap)[s.indices].astype('u1'))
                                other=programs[k,local].draw(reordered,m[swap]);permErr.append(float(np.max(np.abs(other-gpu))))
                                if local:neg['doubleInverseBindMax']=float(np.max(np.abs(programs[k,local].draw(s,m@ib)-gpu)))
                                else:neg['omitRootInverseMax']=float(np.max(np.abs(programs[k,local].draw(s,palette(s,world,ib,np.eye(4)))-gpu)))
                        cross.append(np.linalg.norm(both[0]-both[1],axis=1));e=np.linalg.norm(both[0]-exact,axis=1);err.append(e)
                        if i==4:
                            paintErr=e;point=exact
                    delta=stats(np.concatenate(maxima));paired=stats(np.concatenate(cross));cut=stats(np.concatenate(err))
                    if max(delta['max'],paired['max'])>2e-5 or any(v>2e-5 for v in permErr):raise AssertionError((side,label,k,delta,paired,permErr))
                    retained.append(dict(k=k,frames=len(worlds),feedbackVertices=num,feedbackToPackedCPU=delta,representationsDifference=paired,packedToFullAuthoringError=cut,permutedPaletteMax=permErr or None))
                    if side=='L':art.append((label,k,point,faces,paintErr))
                if min(neg.values())<=.01:raise AssertionError('pose did not distinguish the two coordinate errors')
                peak=int((W>1e-6).sum(1).max());budgets=[]
                for tol in (.05,.01,.001,0.):
                    chosen=choose_path({row['k']:row['packedToFullAuthoringError']['max'] for row in retained},tol)
                    budgets.append(dict(toleranceRootUnits=tol,path=chosen))
                results.append(dict(hand=side,weightSource=label,vertices=len(pts),faces=len(faces),peakInfluences=peak,variants=retained,controls=neg,errorBudgetDecisions=budgets))
        # A nonzero per-influence offset cannot generally be encoded by one common bind coordinate.
        one=np.repeat(np.eye(4)[None],2,axis=0); world=one.copy();world[0,0,3]=2;world[1,1,3]=2
        weights=[[1,1]];local=[[[1,0,0],[1,.5,.25]]];extra=encode_local(local,weights,2)
        picked=programs[2,True].draw(extra,world)[0]
        expected=np.array([1+256/255,2.5*127/255,.25*127/255])
        np.testing.assert_allclose(picked,expected,atol=2e-6)
        np.testing.assert_allclose(full_local(local,weights,world,np.eye(4))[0],[2,1.25,.125])
        opaqueLocalControl=dict(gpu=picked.tolist(),analyticByte=expected.tolist(),fullFloat=[2,1.25,.125])
        if g.glGetError()!=g.GL_NO_ERROR:raise RuntimeError('unexpected final GL error')
    im=Image.new('RGB',(780,450),'#14232c');d=ImageDraw.Draw(im)
    for i,(label,k,P,F,e) in enumerate(art):
        x,y=260*(i%3),225*(i//3);xy=P[:,[0,1]].copy();xy[:,1]*=-1;lo=xy.min(0);hi=xy.max(0);xy=(xy-(lo+hi)*.5)*min(220/max(hi[0]-lo[0],1e-7),160/max(hi[1]-lo[1],1e-7))+[x+130,y+90]
        for t in F[np.argsort(P[F,2].mean(1))]:
            s=min(1,float(e[t].mean())/.04);d.polygon([tuple(a) for a in xy[t]],fill=(int(51+204*s),int(200-122*s),int(175-150*s)))
        d.text((x+10,y+182),f'{label} / {k} joints',fill='white');d.text((x+10,y+199),f'pose peak: {float(e.max()):.5f} root units',fill='white')
    im.save(out/'influence-error.webp',lossless=True)
    report=dict(sourceSHA256=SHA,independentLocalPoint=opaqueLocalControl,driver=meta,coordinateSpace='inverse(renderRoot) @ world @ inverseBind (shared) or inverse(renderRoot) @ world (per-influence local).',root=root.tolist(),frameList=[(name,f) for name,f,_ in worlds],cases=results,heatmap='same left hand; Punch midpoint; teal=0 to orange >=0.04; static visualization of measured transport errors, not the GPU evidence',boundary='Native GL transform feedback, software only if driver reports llvmpipe; no physical mobile device claim. Author weights are sparse; diffuse comparison weights generated from the genuine mesh.')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return results

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    print([(r['hand'],r['weightSource'],r['errorBudgetDecisions']) for r in run(a.asset,a.out)])
