"""Compare two trace directories, independently of their generating renderer."""
import hashlib
import json
import math
from pathlib import Path
import sys

import jsonschema
import numpy as np
from PIL import Image,ImageChops
from tools.routing import read


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def finish(out,report):
    jsonschema.validate(report,read('schemas/verification.json'))
    out.mkdir(parents=True,exist_ok=True)
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n','utf8')
    print(report['case'],report['status'],report['issues'][:1])
    return {'PASS':0,'FAIL':1,'BLOCKED':3}[report['status']]


def issue(report,status,reason,at=None,**details):
    if status=='FAIL' or report['status']=='PASS':
        report['status']=status
    report['issues'].append(dict(atUs=at,reason=reason,**details))


def pixels(path,alpha):
    with Image.open(path) as image:
        data=np.asarray(image.convert('RGBA'),dtype=np.int32)
    if alpha=='straight':
        data[:,:,:3]=(data[:,:,:3]*data[:,:,3:]+127)//255
    elif alpha!='premultiplied':
        raise ValueError('alpha must be straight or premultiplied')
    return data


def compare_image(expected,observed,out,report,at,meta,rois):
    if not expected.is_file() or not observed.is_file():
        issue(report,'BLOCKED','missing screenshot',at)
        return
    report['inputs'][at]=[digest(expected),digest(observed)]
    diff=None
    if meta['alpha']=='straight':
        with Image.open(expected) as a,Image.open(observed) as b:
            if a.mode==b.mode=='RGB' and a.size==b.size and 'transparency' not in a.info and 'transparency' not in b.info:
                if meta['path']=='cpu' and a.tobytes()==b.tobytes():
                    return
                diff=np.asarray(ImageChops.difference(a,b)).max(axis=2)
    if diff is None:
        a,b=[pixels(file,meta['alpha']) for file in (expected,observed)]
        if a.shape!=b.shape:
            issue(report,'FAIL','resolution mismatch',at)
            return
        diff=np.abs(a-b).max(axis=2)
    height,width=diff.shape
    gpu=meta['path']=='gpu'
    if gpu and not rois:
        issue(report,'BLOCKED','missing ROI',at)
        return
    regions=rois if gpu else {'canvas':[0,0,width,height]}
    for name,(x,y,w,h) in regions.items():
        if x<0 or y<0 or w<=0 or h<=0 or x+w>width or y+h>height:
            issue(report,'BLOCKED','invalid ROI',at,roi=name)
            continue
        roi=diff[y:y+h,x:x+w]
        fraction=float((roi<=(3 if gpu else 1)).mean())
        if fraction < (.99 if gpu else 1):
            heat=Image.fromarray(np.minimum(diff.astype(np.uint16)*8,255).astype('uint8'))
            filename=f'heat-{int(at)}.png'
            heat.save(out/filename)
            issue(report,'FAIL','pixel mismatch',at,roi=name,within=fraction,
                  maxChannel=int(roi.max()),heatmap=filename)


def rotation(a,b):
    if len(a)!=4 or len(b)!=4:
        raise ValueError('quaternion length')
    for q in (a,b):
        if not np.isfinite(q).all() or np.linalg.norm(q)<1e-12:
            raise ValueError('invalid quaternion')
    d=abs(float(np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b))))
    return math.degrees(2*math.acos(min(1.,d)))


def compare_frames(ref,actual,out,report,gold,got):
    meta=gold['meta']
    if 'case' in meta and (meta['case']!=report['case'] or got['meta'].get('case')!=report['case']):
        issue(report,'FAIL','case mismatch')
        return
    if any(not meta.get(k) or got['meta'].get(k)!=meta[k] for k in
           ('camera','alpha','colorSpace','path','seedId','assetHash')):
        issue(report,'BLOCKED','incompatible camera, color, path, seed or asset')
        return
    if meta['path'] not in ('gpu','cpu'):
        raise ValueError('render path')
    if not all(got['meta'].get(k) for k in ('device','build')):
        issue(report,'BLOCKED','missing device or build')
        return
    if meta['path']=='gpu' and not got['meta'].get('physical'):
        issue(report,'BLOCKED','missing physical device evidence')
    report['meta']=got['meta']
    frames=gold['frames']
    if not frames or not got['frames']:
        issue(report,'BLOCKED','empty trace')
        return
    previous=None
    metrics=report['metrics']=dict(transforms=0,positionM=0,rotationDeg=0,keypoints=0,keypointPx=0,events=0)
    for f,g in zip(frames,got['frames']):
        at=f['atUs']
        if not isinstance(at,str) or (previous is not None and int(at)<=previous):
            raise ValueError('expected ordered decimal timestamps')
        previous=int(at)
        report['samples']+=1
        metrics['events']+=len(g.get('events',[]))
        fields=['atUs','frame','generation','events','dispose','mask']
        fields.extend(k for k in ('logicalUs','phaseUs','eye','state','slots','lock','baked') if k in f)
        for k in fields:
            if k not in f or k not in g:
                issue(report,'BLOCKED','missing '+k,at)
            elif f[k]!=g[k]:
                issue(report,'FAIL',k,at,expected=f[k],observed=g[k])
        if g.get('uploadedGeneration')!=g.get('generation'):
            issue(report,'FAIL','stale upload',at)
        for group in ('joints','roots'):
            if group=='roots' and group not in f:
                continue
            if f[group].keys()!=g[group].keys():
                issue(report,'FAIL',group+' set',at)
            for joint,value in f[group].items():
                if joint not in g[group]:
                    continue
                current=g[group][joint]
                pos=math.dist(value['p'],current['p'])
                angle=rotation(value['q'],current['q'])
                metrics['transforms']+=1
                if math.isfinite(pos):
                    metrics['positionM']=max(metrics['positionM'],pos)
                metrics['rotationDeg']=max(metrics['rotationDeg'],angle)
                if not math.isfinite(pos) or pos>(1e-4 if meta['path']=='gpu' else 1e-5) or angle>.01:
                    issue(report,'FAIL',group[:-1],at,joint=joint,position=pos if math.isfinite(pos) else None,degrees=angle)
        for point,p in f.get('keypoints',{}).items():
            error=math.dist(p,g['keypoints'][point]) if point in g.get('keypoints',{}) else math.inf
            if math.isfinite(error):
                metrics['keypoints']+=1
                metrics['keypointPx']=max(metrics['keypointPx'],error)
            if not error<=1:
                issue(report,'FAIL','keypoint',at,point=point)
        compare_image(ref/f['image'],actual/g['image'],out,report,at,meta,f.get('rois'))
    if len(frames)!=len(got['frames']):
        longer=max((frames,got['frames']),key=len)
        issue(report,'FAIL','frame count',longer[report['samples']]['atUs'])


def verify(case,ref,actual,out):
    report=dict(version='1.0.0',case=case,status='PASS',inputs={},issues=[],samples=0,command=sys.argv)
    out.mkdir(parents=True,exist_ok=True)
    try:
        traces=[]
        for role,base in [('reference',ref),('actual',actual)]:
            path=base/'trace.json'
            report['inputs'][role]=digest(path)
            traces.append(json.loads(path.read_text('utf8')))
        if ref.resolve()==actual.resolve():
            raise ValueError('reference and actual must be independent')
        compare_frames(ref,actual,out,report,*traces)
    except (FileNotFoundError,KeyError) as error:
        issue(report,'BLOCKED',str(error))
    except (TypeError,ValueError,OSError) as error:
        issue(report,'FAIL',str(error))
    return finish(out,report)
