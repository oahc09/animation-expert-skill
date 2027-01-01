"""Static landmark experiment. Robot is a development subject; secondary CesiumMan checks abstention, not PCK."""
import argparse,hashlib,json,struct
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.mesh_rig import fit
from tools.mesh_rig_case import mesh,score,SPEC
from tools.rig_connectors import refine,parts
from tools.robot_motion import SHA

CONTROL_SHA='b7001eaeea8254bd44773bcd247e78696d94169388fbb2a1800fc69434e777d9'
CONTROL_COMMIT='6927e3f720516e33929f0361d564a2c075f4b3d2'

def cesium_bind(path):
    b=Path(path).read_bytes()
    if hashlib.sha256(b).hexdigest()!=CONTROL_SHA:raise ValueError('expected pinned CesiumMan control')
    n=struct.unpack_from('<I',b,12)[0];g=json.loads(b[20:20+n]);raw=b[28+n:]
    primitive=g['meshes'][0]['primitives'][0]
    def accessor(i,dtype,k,component):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
        assert a['componentType']==component and v.get('byteStride',k*np.dtype(dtype).itemsize)==k*np.dtype(dtype).itemsize
        return np.frombuffer(raw,dtype,count=a['count']*k,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
    p=accessor(primitive['attributes']['POSITION'],'<f4',3,5126);f=accessor(primitive['indices'],'<u2',1,5123).reshape(-1,3)
    # Apply declared scene root and armature orientations to bind-mesh coordinates.
    m=np.array(g['nodes'][0]['matrix']).reshape(4,4).T@np.array(g['nodes'][1]['matrix']).reshape(4,4).T
    return (p@m[:3,:3].T+m[:3,3])[f]


def run(asset,control,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    tri,M,g=mesh(asset);template=[dict(id=n,parent=p,normalized=v) for n,p,v,_ in SPEC]
    results=[];candidates=[];old=None
    for resolution in (32,48):
        base=fit(tri,template,resolution,align_trunk=True);got,why=refine(tri,base)
        by={n['id']:n for n in got['nodes']}
        for n in base['nodes']:
            if n['id'] not in why['edited']:np.testing.assert_array_equal(n['world'],by[n['id']]['world'])
        results.append(dict(resolution=resolution,base=score(base,M,g,'world'),refined=score(got,M,g,'world'),method=why,decision=got['decision']))
        candidates.append(got);old=base
    negative=cesium_bind(control);baseNeg=fit(negative,template,32,align_trunk=True);afterNeg,whyNeg=refine(negative,baseNeg)
    if whyNeg['status']!='UNSUPPORTED' or afterNeg!=baseNeg:raise ValueError('continuous body should not receive a fabricated rigid neck joint')
    # Reverse face traversal; vertices in each triangle are also permuted cyclically.
    altered=np.roll(tri[::-1],1,axis=1);again,w=refine(altered,old)
    delta=max(np.linalg.norm(np.array(a['world'])-b['world']) for a,b in zip(again['nodes'],candidates[-1]['nodes']))
    if delta>1e-6 or w['edited']!=['neck','head']:raise ValueError('traversal changed landmarks')
    # A genuine present user pin takes precedence even when a connector is geometrically supported.
    pn=next(n for n in old['nodes'] if n['id']=='neck');locked=fit(tri,template,48,{pn['id']:pn['world']},True);noEdit,wl=refine(tri,locked)
    if noEdit!=locked or wl['status']!='UNSUPPORTED':raise ValueError('explicit pin overridden')
    image=Image.new('RGB',(800,440),'#15222a');d=ImageDraw.Draw(image)
    lo,hi=np.array(old['worldBounds']);before={n['id']:n for n in old['nodes']};after={n['id']:n for n in candidates[-1]['nodes']}
    for col,axis in enumerate((0,2)):
        k=min(340/(hi[axis]-lo[axis]),350/(hi[1]-lo[1]))
        def xy(pt):return (col*400+200+k*(pt[axis]-(lo[axis]+hi[axis])/2),12+k*(hi[1]-pt[1]))
        for face in tri:d.polygon([xy(v) for v in face],fill='#385159')
        for name,_,_,i in SPEC:
            a=after[name]
            if a['parent']:d.line([xy(a['world']),xy(after[a['parent']]['world'])],fill='#70cdb5',width=2)
            if name in ('neck','head'):
                x,y=xy(before[name]['world']);d.rectangle((x-3,y-3,x+3,y+3),outline='#df86c0',width=2)
            x,y=xy(M[i,:3,3]);d.ellipse((x-5,y-5,x+5,y+5),outline='#ffb660',width=2)
            x,y=xy(a['world']);d.ellipse((x-2,y-2,x+2,y+2),fill='#72f8db')
        d.text((col*400+20,385),('Front' if axis==0 else 'Side')+' | pink: old head and neck',fill='white')
        d.text((col*400+20,403),'green: refined   amber rings: authored',fill='white')
    image.save(out/'overlay.webp',lossless=True)
    report=dict(assetSHA256=SHA,sourceTriangles=len(tri),evaluation='same rig, development evidence, not blind. Solver has positions+template, evaluator separately uses original model joint transforms.',resolutions=results,faceOrderMaxChange=float(delta),precedence=wl,heldOutAbstention=dict(asset='CesiumMan (Cesium 2017, CC BY 4.0, trademark not used)',commit=CONTROL_COMMIT,sha256=CONTROL_SHA,triangles=len(negative),parts=len(parts(negative)[0]),result=whyNeg,untouched=True,evaluates='abstention only; no joint accuracy claimed'))
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');(out/'candidates.json').write_text(json.dumps(candidates,indent=2)+'\n');return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True);p.add_argument('--control',required=True);p.add_argument('--out',required=True);a=p.parse_args();r=run(a.asset,a.control,a.out)
    print([(v['resolution'],v['base']['namedCorrect'],v['refined']['namedCorrect'],v['refined']['directedSpatialEdgeF1']) for v in r['resolutions']],r['heldOutAbstention'])
