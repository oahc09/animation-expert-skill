"""Verify named source bone setup sections against independent 3x3 geometry. Never redistribute input."""
from collections import Counter
from pathlib import Path
import argparse,hashlib,json,math
import numpy as np
from tools.rig_import import setup,InputError
BLOBS={'stretchyman':'5b897589693886f1754be18d557a19ab6c449b57','raptor':'17fc3ae8a2c6762497cf28bd00b68011bfe7efe5'}
BONE_FIELDS={'name','parent','inherit','x','y','rotation','shearX','shearY','scaleX','scaleY'}
def rot(r):
    a=np.deg2rad(r);return np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
def independent(bones):
    by={};ordinary={}
    for v in bones:
        p=by.get(v.get('parent'),np.eye(3));fallback=ordinary.get(v.get('parent'),np.eye(3))
        r=v.get('rotation',0);sx=v.get('scaleX',1);sy=v.get('scaleY',1)
        shear=np.column_stack([rot(v.get('shearX',0))[:,0]*sx,rot(v.get('shearY',0))[:,1]*sy])
        raw=np.eye(3);raw[:2,:2]=rot(r)@shear;raw[:2,2]=[v.get('x',0),v.get('y',0)]
        naive=fallback@raw;mat=p@raw;k=p[:2,:2]
        mode=v.get('inherit','normal') if v.get('parent') else 'normal'
        if mode=='onlyTranslation':mat[:2,:2]=raw[:2,:2]
        elif mode.startswith('noScale'):
            transformed=k@rot(r)[:,0];u=transformed/np.linalg.norm(transformed)
            # Construct an orthogonal 2-D basis by perpendicular nullspace and enforce orientation.
            normal=np.array([u[1],-u[0]]);basis=np.column_stack([u,normal])
            target=-1 if mode=='noScale' and np.linalg.det(k)<0 else 1
            if np.sign(np.linalg.det(basis))!=target:basis[:,1]*=-1
            mat[:2,:2]=basis@shear
        elif mode=='noRotationOrReflection':
            first=k[:,0];theta=np.rad2deg(np.arctan2(first[1],first[0]));axis=rot(theta)
            # Unsigned perpendicular height from a QR-like projection, not determinant/first length.
            heights=(np.linalg.norm(first),abs(np.dot(axis[:,1],k[:,1])))
            mat[:2,:2]=axis@np.diag(heights)@rot(r-theta)@shear
        by[v['name']]=mat;ordinary[v['name']]=naive
    return by,ordinary

def dataset(path,name):
    buf=path.read_bytes();digest=hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()
    if digest!=BLOBS[name]:raise ValueError('unexpected source')
    d=json.loads(buf);bones=[{k:v for k,v in b.items() if k in BONE_FIELDS} for b in d['bones']]
    rows=[];max_error=0
    for label,cfg in [('authored',{}),('mirror-nonuniform',{'rotation':21,'scaleX':-1.8,'scaleY':.53,'shearY':18}),('double-negative',{'rotation':-28,'scaleX':-.62,'scaleY':-1.41,'shearY':-11})]:
        pose=[{**b,**(cfg if 'parent'not in b else {})} for b in bones]
        got=setup({'skeleton':{'spine':d['skeleton']['spine']},'bones':pose},'spine42',[])['world']
        expected,ordinary=independent(pose);err=[];changing=[]
        for b in pose:
            k=b['name'];x=expected[k];naive=ordinary[k];ordered=np.array([x[0,0],x[0,1],x[1,0],x[1,1],x[0,2],x[1,2]])
            err.append(float(np.max(abs(ordered-np.asarray(got[k])))))
            if np.max(abs(x-naive))>1e-6:changing.append(k)
        m=max(err);assert m<1e-8;max_error=max(max_error,m)
        rows.append({'setup':label,'worldBoneCount':len(pose),'maxAbs':m,'ordinaryMultiplicationDisagreements':len(changing)})
    return {'model':name,'gitBlob':digest,'sourceVersion':d['skeleton']['spine'],'originalModes':dict(Counter(b.get('inherit','normal') for b in bones)),
            'results':rows,'boundaries':'projected bone setup only; no conditional skins, IK, authored animation, commercial runtime, or rendering claimed'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source_directory',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    rows=[dataset(a.source_directory/(n+'.json'),n) for n in BLOBS];a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps({'sourceCommit':'0cc0803ea7003a51a1939b87262c8bedb4986494','rows':rows},indent=2)+'\n');print(rows)
