"""Reconstruct an explicitly two-dimensional guide, keep unknown intervals invisible, export editable glTF channels.
Timestamps refer to input video frames, not variable inference execution times. No video or mesh ground truth is read here.
"""
import argparse,base64,json
from pathlib import Path
import numpy as np
from tools.visible_tracks import fit_visible_layer

def vec(p,size):
    a=np.asarray(p,float)
    if a.shape!=(size,) or not np.isfinite(a).all():raise ValueError('expected finite vector')
    return a
def rebuild(data,patches=()):
    frames=data['frames'];ids=data['ids'];groups=data['groups'];n=len(ids)
    if len(frames)<2 or n<3 or len(set(ids))!=n or len(groups)!=n:raise ValueError('distinct named points and layer per point required')
    times=[r['timeUs'] for r in frames]
    if any(type(t)!=int for t in times) or any(b<=a for a,b in zip(times,times[1:])):raise ValueError('monotone integer source times required')
    patched={}
    for p in patches:
        key=(p['timeUs'],p['id'])
        if key[0] not in times[1:-1] or key[1] not in ids or key in patched:raise ValueError('unknown, duplicate or endpoint edit')
        patched[key]=vec(p['xy'],2).tolist() if p['xy'] is not None else None
    if any(len(r['points'])!=n for r in frames):raise ValueError('point count changed')
    first=frames[0];rest=np.array([vec(v,2)-vec(first['cameraOffset'],2) for v in first['points']])
    last={};out=[]
    for i,f in enumerate(frames):
        time=times[i];cam=None if f['cameraOffset'] is None else vec(f['cameraOffset'],2);pts=[patched.get((time,k),p) for k,p in zip(ids,f['points'])]
        if any(p is not None and cam is None for p in pts) and i in (0,len(times)-1):raise ValueError('cannot preserve a stabilized endpoint without measured camera transform')
        q=[vec(p,2)-cam if p is not None and cam is not None else None for p in pts];v=[None]*n;states={}
        for layer in dict.fromkeys(groups):
            ix=[j for j,k in enumerate(groups) if k==layer]
            obs=[{'cameraStabilized':None if q[j] is None else q[j].tolist(),'confidence':1.} for j in ix]
            sol=fit_visible_layer(rest[ix],obs,last.get(layer));states[layer]=sol['status']
            for j,p in zip(ix,sol['keys']):v[j]=p
            last[layer]=sol
        # Camera-stabilized endpoint locks and explicit manual overrides are exact even if there are too few points for the solver.
        for j,k in enumerate(ids):
            if i in (0,len(times)-1) or (time,k) in patched:v[j]=None if q[j] is None else q[j].tolist()
        out.append({'timeUs':time,'xy':v,'layerFit':states,'manualIds':[k for k in ids if (time,k) in patched]})
    return dict(format='animation-guide-2d/1',frame='reference camera, X right/Y down in pixels',ids=ids,groups=groups,frames=out)

def design_fill(guide,spans):
    """Explicit artistic alternate, never reclassify a hidden interval as an observation."""
    from copy import deepcopy
    g=deepcopy(guide);g['scope']='authored interpolation alternate, not new video evidence';idx={r['timeUs']:i for i,r in enumerate(g['frames'])}
    for r in g['frames']:r['generatedIds']=[]
    for s in spans:
        j=g['ids'].index(s['id']);a,b=idx[s['fromUs']],idx[s['toUs']];rows=g['frames']
        if b-a<2 or rows[a]['xy'][j] is None or rows[b]['xy'][j] is None:raise ValueError('two observable distinct endpoint keys required')
        x=vec(rows[a]['xy'][j],2);y=vec(rows[b]['xy'][j],2)
        if any(rows[i]['xy'][j] is not None for i in range(a+1,b)):raise ValueError('do not overwrite a known or previously generated key')
        for i in range(a+1,b):
            t=(rows[i]['timeUs']-s['fromUs'])/(s['toUs']-s['fromUs']);u=t*t*(3-2*t);rows[i]['xy'][j]=(x+(y-x)*u).tolist();rows[i]['generatedIds'].append(s['id'])
    return g

def gltf(g):
    names=g['ids'];fr=g['frames'];src=[f['timeUs'] for f in fr];t=np.asarray([(s-src[0])/1e6 for s in src],dtype='<f4')
    if not np.all(np.diff(t)>0):raise ValueError('distinct input times collapse when quantized to glTF float32 seconds')
    blob=bytearray();views=[];access=[];nodes=[];sam=[];chan=[]
    def pack(arr,kind):
        a=np.array(arr,dtype='<f4');offset=len(blob);raw=a.tobytes();blob.extend(raw);index=len(views);views.append({'buffer':0,'byteOffset':offset,'byteLength':len(raw)})
        ac={'bufferView':index,'componentType':5126,'count':len(a),'type':kind};m=a.reshape(len(a),-1);ac.update(min=m.min(0).tolist(),max=m.max(0).tolist());access.append(ac);return index
    ti=pack(t,'SCALAR')
    for j,name in enumerate(names):
        val=np.zeros(2);xyz=[];sc=[]
        for f in fr:
            p=f['xy'][j];show=p is not None
            if show:val=vec(p,2)
            xyz.append([val[0],-val[1],0.]);sc.append([float(show)]*3)
        nodes.append({'name':name,'translation':xyz[0],'scale':sc[0],'extras':{'pointId':name,'sourceLayer':g['groups'][j]}})
        for path,arr in [('translation',xyz),('scale',sc)]:
            ix=len(sam);sam.append({'input':ti,'output':pack(arr,'VEC3'),'interpolation':'STEP'});chan.append({'sampler':ix,'target':{'node':j,'path':path}})
    return {'asset':{'version':'2.0','generator':'animation-expert-skill editable 2D guide'},'scene':0,'scenes':[{'nodes':list(range(len(names)))}],'nodes':nodes,'animations':[{'name':'ObservedGuide','samplers':sam,'channels':chan}],'accessors':access,'bufferViews':views,'buffers':[{'byteLength':len(blob),'uri':'data:application/octet-stream;base64,'+base64.b64encode(blob).decode()}],'extras':{'sourceTimesUs':src,'generatedIdsByFrame':[r.get('generatedIds',[]) for r in fr],'origin':'source pixels to right-handed XY; no mesh, hidden guide has zero scale; sample and hold, not hidden motion synthesis'}}

def save(out,g):
    out.mkdir(parents=True,exist_ok=False)
    for k,v in [('guide.json',g),('guide.gltf',gltf(g))]:(out/k).write_text(json.dumps(v,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('observations',type=Path);p.add_argument('--edits',type=Path);p.add_argument('--design-fill',type=Path,help='create a separate authored alternate; never classify fills as measured');p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    g=rebuild(json.loads(a.observations.read_bytes()),json.loads(a.edits.read_bytes()) if a.edits else []);save(a.out,design_fill(g,json.loads(a.design_fill.read_bytes())) if a.design_fill else g)
