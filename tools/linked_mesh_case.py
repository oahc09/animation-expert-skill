"""Evaluate the pinned public source attachment records without publishing its geometry or artwork."""
import argparse,copy,hashlib,json,math
from collections import Counter
from pathlib import Path
import numpy as np
from tools.linked_meshes import resolve_assets, Slot
BLOB='1b98ebbedba4a09968a7a32175259d3e31a3c784'
SOURCE='https://github.com/EsotericSoftware/spine-runtimes/blob/0cc0803ea7003a51a1939b87262c8bedb4986494/examples/mix-and-match/export/mix-and-match-pro.json'

def evaluate(path):
 data=path.read_bytes()
 if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=BLOB:raise ValueError('different source revision')
 doc=json.loads(data);all_items={(s['name'],slot,name):v for s in doc['skins'] for slot,items in s.get('attachments',{}).items() for name,v in items.items()}
 kinds=Counter(a.get('type','region') for a in all_items.values());links=[k for k,v in all_items.items() if 'parent'in v];selected={}
 def add(k):
  if k in selected:return
  selected[k]=v=all_items[k]
  if 'parent' in v:add((v.get('skin','default'),k[1],v['parent']))
 for k in links:add(k)
 projected={}
 for (s,slot,name),v in selected.items():projected.setdefault(s,{}).setdefault(slot,{})[name]=copy.deepcopy(v)
 bone_names=[b['name'] for b in doc['bones']]
 r,_=resolve_assets([{'name':s,'attachments':items} for s,items in projected.items()],
    [{k:s[k] for k in ('name','bone','attachment') if k in s} for s in doc['slots']],bone_names,set(bone_names))
 rows=[]
 for key in links:
  a=r[key];q=Slot();q.select(a);raw=selected[a.source];v=raw['vertices'];ids=[];dst=[];xy=[];w=[];pos=0
  for vi in range(len(raw['uvs'])//2):
   n=v[pos];pos+=1
   for _ in range(n):
    b,x,y,weight=v[pos:pos+4];pos+=4;ids.append(b);xy.append([x,y]);dst.append(vi);w.append(weight)
  assert pos==len(v) and a.geometry is r[a.source].geometry and a.owner==(all_items[key].get('skin','default'),key[1],all_items[key]['parent'])
  ids=np.array(ids);dst=np.array(dst);xy=np.array(xy);w=np.array(w);trials=[]
  for phase in (0,.3,1.4):
   theta=np.arange(len(bone_names))*.037+phase;cs=np.cos(theta);sn=np.sin(theta)
   m=np.stack((cs*(1+phase*.03),-sn,sn,cs*(1-phase*.02),4*sn,-3*cs),axis=-1)
   bound=dict(zip(bone_names,m.tolist()))
   for deformed in (False,True):
    offsets=np.stack((np.sin(np.arange(len(w))*.23+phase),np.cos(np.arange(len(w))*.17-phase)),axis=-1)*(.41 if deformed else 0)
    q.deform(offsets.ravel().tolist())
    author=xy+offsets
    probes=np.einsum('nij,nj->ni',m[ids,0:4].reshape(-1,2,2),author)+m[ids,4:]
    expected=np.zeros((np.max(dst)+1,2));np.add.at(expected,dst,probes*w[:,None])
    actual=np.array(q.positions(bound)).reshape(-1,2)
    error=float(np.max(abs(expected-actual)));assert error<1e-9
    trials.append(error)
  sums=np.bincount(dst,weights=w)
  rows.append(dict(key=list(key),geometrySource=list(a.source),timelineBinding=list(a.owner),vertices=len(raw['uvs'])//2,
     influences=len(w),triangles=len(a.geometry.triangles)//3,deformFloats=a.geometry.deform_size,weightSumRange=[round(float(sums.min()),8),round(float(sums.max()),8)],
     comparisons=len(trials),maxDelta=max(trials)))
 return {'source':SOURCE,'gitBlob':BLOB,'sourceVersion':doc['skeleton']['spine'],'census':dict(sorted(kinds.items())),'totalSourceBones':len(bone_names),
    'attachmentScope':len(selected),'sourceLinks':len(rows),'worldComparisons':sum(q['comparisons'] for q in rows),'rows':rows,
    'limitations':'Six source-declared linked meshes only; named source bone indices and real authored influence/triangle data, but controlled affine poses and per-influence offsets, not a full source skeleton, clip, image, or vendor executable. No third-party data is bundled.'}

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 if a.source.resolve()==a.out.resolve():raise ValueError('choose a separate output')
 report=evaluate(a.source);a.out.parent.mkdir(exist_ok=True,parents=True);a.out.write_text(json.dumps(report,indent=2)+'\n')
 print(report['sourceLinks'],report['worldComparisons'],max(r['maxDelta'] for r in report['rows']))
