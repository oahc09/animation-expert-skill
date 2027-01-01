"""Two open overlapping swatches drafted from a real Fox shoulder; target barycentric weights withheld."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.fox_motion import Fox,SHA
from tools import robot_motion as rm
from tools.garment_transfer import transfer
from tools.volumetric_binding import pack

def run(asset,out):
    if out.exists():raise FileExistsError(out)
    out.mkdir(parents=True);fx=Fox(asset);vertices=fx.p.astype(float);tri=vertices.reshape(-1,3,3);faces=np.arange(len(vertices)).reshape(-1,3);c=tri.mean(1)
    norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);length=np.linalg.norm(norm,axis=1);good=length>1e-8;norm[good]/=length[good,None]
    sel=np.flatnonzero(good&(c[:,2]>8)&(c[:,2]<33)&(c[:,1]>18)&(c[:,1]<54)&(c[:,0]>1))
    if len(sel)<12:raise AssertionError('no substantial actual shoulder region')
    full=np.zeros((len(vertices),len(fx.nodes)+1))
    for i in range(4):np.add.at(full,(np.arange(len(vertices)),fx.indices[:,i]),fx.weights[:,i])
    # Draft independent interior vertices; never feed generating face ID/barycentric coordinates to transfer().
    bary=np.array([[.68,.19,.13],[.14,.70,.16],[.12,.18,.70]])
    posed_bases=np.einsum('ij,fjk->fik',bary,tri[sel]);cloth=posed_bases+norm[sel,None,:]*.32
    original=np.einsum('ij,fjk->fik',bary,full[faces[sel]]).reshape(-1,full.shape[1])
    # Adversarial physically NEARER second open binding layer; its separate rigid rig is authored by the benchmark.
    lining=(tri[sel]+norm[sel,None,:]*.30).reshape(-1,3);sv=np.concatenate((vertices,lining));sf=np.r_[faces,np.arange(len(lining)).reshape(-1,3)+len(vertices)]
    sw=np.zeros((len(sv),full.shape[1]));sw[:len(vertices)]=full;sw[len(vertices):,-1]=1
    tags=np.array(['body']*len(faces)+['lining']*len(sel),dtype='<U8');tags[sel]='shoulder'
    mono=['body','shoulder','lining'];sets={'nearestAcrossLayers':mono,'bodyOnly':['body','shoulder'],'shoulderOnly':['shoulder']}
    flat=cloth.reshape(-1,3);posed=[];names=[]
    for k,(ts,pose) in fx.sequences.items():
        for i in np.linspace(0,len(ts)-1,6,dtype=int):
            poseMatrices=rm.matrices(fx.g,tuple(p[i:i+1] for p in pose))[0,fx.nodes]@fx.inv
            line=np.eye(4);line[:3,3]=[0,0,4*np.sin(i+.5)];m=np.concatenate((poseMatrices,line[None]))[:,:3,:]
            posed.append(np.einsum('jab,vb->vja',m,np.c_[flat,np.ones(len(flat))]));names.append(k+':'+str(i))
    a=np.array(posed);skin=lambda w:np.einsum('vj,fvjk->fvk',w,a)
    truth=skin(original);rows={};panels=[];weights={}
    for name,label in sets.items():
        x=transfer(flat,sv,sf,sw,tags,[label]*len(flat),1.)
        if any(z['status']!='BOUND' for z in x):raise AssertionError('unexpected unresolved skin: '+str([z for z in x if z['status']!='BOUND'][:2]))
        w=np.array([z['weights'] for z in x]);weights[name]=w;actual=skin(w);error=np.linalg.norm(actual-truth,axis=-1)
        zero=np.array([z['triangle'] in sel for z in x]);stats={}
        for n in [2,4,8]:
            ix,byte,wp,lost=pack(w,n);ep=np.linalg.norm(skin(wp)-truth,axis=-1)/fx.h
            stats[str(n)]=dict(p95PoseErrorOverHeight=float(np.percentile(ep,95)),maxLostWeight=float(np.max(lost)),byteSumMin=int(byte.sum(1).min()),byteSumMax=int(byte.sum(1).max()))
        rows[name]=dict(donorIsLining=int(sum(tags[z['triangle']]=='lining' for z in x)),donorIsOriginalShoulder=int(zero.sum()),poseP95OverHeight=float(np.percentile(error/fx.h,95)),maxPoseErrorOverHeight=float(np.max(error/fx.h)),meanWeightL1=float(np.abs(w-original).sum(1).mean()),pack=stats)
        panels.append((name,actual[8],error[8]))
    expected=rows['nearestAcrossLayers'];safe=rows['shoulderOnly']
    if expected['donorIsLining']<len(flat)//2 or safe['donorIsLining'] or safe['poseP95OverHeight']>=expected['poseP95OverHeight']:raise AssertionError('failed to distinguish layered bind')
    probes=transfer([flat[0],[1e3,1e3,1e3]],sv,sf,sw,tags,[['missing'],['shoulder']],1.)
    if [z['status'] for z in probes]!=['NO_DONOR','OUTSIDE_REACH']:raise AssertionError('unknown/far garment incorrectly accepted')
    # Draw separate transferred triangle swatches and corresponding known construction-reference contours.
    im=Image.new('RGB',(750,250),'#17252d');draw=ImageDraw.Draw(im)
    proj=lambda v:np.c_[v[:,2]+.28*v[:,0],-v[:,1]+.08*v[:,0]]
    allxy=proj(np.concatenate([truth[8]]+[v for _,v,e in panels]));lo=allxy.min(0);hi=allxy.max(0);scale=min(210/(hi[0]-lo[0]),194/(hi[1]-lo[1]))
    for n,(name,v,err) in enumerate(panels):
        xy=(proj(v)-(lo+hi)*.5)*scale+[n*250+125,112];ref=(proj(truth[8])-(lo+hi)*.5)*scale+[n*250+125,112]
        for face in ref.reshape(-1,3,2):draw.polygon(list(map(tuple,face)),outline='#a5c8bd')
        for face,color in zip(xy.reshape(-1,3,2),err.reshape(-1,3).mean(1)):
            t=min(1,float(color/(.045*fx.h)));draw.polygon(list(map(tuple,face)),fill=(int(34+210*t),int(215-113*t),int(170-110*t)))
        draw.text((n*250+11,224),name+'  |  '+names[8],fill='white')
    im.save(out/'swatches.webp',lossless=True)
    # Compact editable artifact, 4 palette entries/weights per garment vertex.
    active,packed,_,_=pack(weights['shoulderOnly'],4);(out/'binding.json').write_text(json.dumps({'sourceSHA256':SHA,'license':'CC BY 4.0; attribution and modifications: docs/quadruped-edit-2027-01-01.md','layout':'independent open triangles, original base-pose world units; skin slots refer to Fox glTF node IDs, fictitious lining never appears','triangles':np.arange(len(flat)).reshape(-1,3).tolist(),'positions':np.round(flat,7).tolist(),'nodeIds':np.r_[fx.nodes,-1][active].tolist(),'weightsUnorm8':packed.tolist()},separators=(',',':'))+'\n')
    data=dict(source=SHA,vertices=len(flat),openFaces=len(sel),evaluatedPoses=names,synthetic='Both open cloth layers and the independent lining bone are deliberately drafted controls; Fox actor geometry, skin donor and animation are original. Ground truth is construction barycentric skin, not a hidden artist-authored garment.',rows=rows,rejections=probes)
    (out/'report.json').write_text(json.dumps(data,indent=2)+'\n');return data
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();d=run(a.asset,a.out);print(d['vertices'],[(k,v['donorIsLining'],v['poseP95OverHeight']) for k,v in d['rows'].items()])
