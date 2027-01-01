"""Optional skinning-workbench prior from a previously corrected animal in a named authoring family.
This reads no model internals, motion or score keys when applied. World coordinates in the same canonical Y-up,+Z-forward frame.
"""
import argparse,hashlib,json
from copy import deepcopy
from pathlib import Path
import numpy as np

def world(rig):
    if rig['decision']!='CANDIDATE' or not rig.get('nodes'):raise ValueError('cannot silently fill a rejected or missing four-legged shape')
    n={v['id']:np.asarray(v['world'],float) for v in rig['nodes']}
    if len(n)!=len(rig['nodes']) or any(x.shape!=(3,) or not np.isfinite(x).all() for x in n.values()):raise ValueError('invalid rig coordinates')
    return n

def axes(n):
    # Per-character limb spread, grounded trunk height and wheelbase; not overall AABB including ears, tail or antlers.
    feet=np.array([n[k+s+'Tip'] for k in ('hind','fore') for s in ('Minus','Plus')])
    size=np.array([feet[[1,3],0].mean()-feet[[0,2],0].mean(),np.mean([n['pelvis'][1],n['chest'][1]])-feet[:,1].mean(),feet[2:,2].mean()-feet[:2,2].mean()])
    if np.min(size)<=1e-5*np.max(size) or np.min(size)<=0:raise ValueError('unresolved four-foot body axes')
    return size

def calibrate(rig,corrections,family):
    n=world(rig);size=axes(n)
    if not family.strip() or not corrections or not set(corrections)<=n.keys():raise ValueError('named family and known corrected IDs required')
    offsets={}
    for k,p in corrections.items():
        q=np.asarray(p,float)
        if q.shape!=(3,) or not np.isfinite(q).all():raise ValueError('invalid user-corrected pivot')
        offsets[k]=((q-n[k])/size).tolist()
    return dict(version=1,family=family,offsets=offsets,baseSHA256=hashlib.sha256(json.dumps(rig,sort_keys=True).encode()).hexdigest())

def apply(rig,preset,family,pins=None):
    if preset.get('version')!=1 or not family or family!=preset.get('family'):raise ValueError('explicit matching rig family required')
    if rig['decision']!='CANDIDATE':return deepcopy(rig)
    n=world(rig);size=axes(n);pins=pins or {}
    if not set(preset['offsets'])<=n.keys() or not set(pins)<=n.keys():raise ValueError('unknown calibrated or locked joint')
    new=deepcopy(rig)
    for k in n:
        corr=np.asarray(preset['offsets'].get(k,[0,0,0]),float)
        if corr.shape!=(3,) or not np.isfinite(corr).all():raise ValueError('invalid normalized offset')
        n[k]=np.asarray(pins[k],float) if k in pins else n[k]+corr*size
        if n[k].shape!=(3,) or not np.isfinite(n[k]).all():raise ValueError('invalid pinned joint')
    for v in new['nodes']:
        k=v['id'];p=v['parent'];v['world']=n[k].tolist();v['localRestTranslation']=(n[k]-(n[p] if p else 0)).tolist()
        if p and np.linalg.norm(n[k]-n[p])<=np.linalg.norm(size)*1e-8:raise ValueError('zero-length deformation bone')
        v['locked']=k in pins
    new['priorFamily']=family;new['scope']='user-selected, individually calibrated authoring-family prior; not target-independent anatomy'
    return new

def main():
    p=argparse.ArgumentParser();p.add_argument('operation',choices=['learn','apply']);p.add_argument('rig',type=Path);p.add_argument('input',type=Path);p.add_argument('--family',required=True);p.add_argument('--pins',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    rig=json.loads(a.rig.read_bytes());v=json.loads(a.input.read_bytes())
    if a.operation=='learn' and a.pins:raise ValueError('pins apply only when editing')
    res=calibrate(rig,v,a.family) if a.operation=='learn' else apply(rig,v,a.family,json.loads(a.pins.read_bytes()) if a.pins else None)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('x') as fd:json.dump(res,fd,indent=2,allow_nan=False);fd.write('\n')
if __name__=='__main__':main()
