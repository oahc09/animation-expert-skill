"""Sample supported 5.5 source-local offsets without using the reference runtime; build native-axis adapter inputs."""
import argparse,json
from pathlib import Path
from tools.dragonbones_asset import decode,sample_offset
def build(fixture):
    test=json.loads(fixture.read_bytes());doc=test['skeleton'];a=doc['armature'][0]
    # Empty slot/skin lists have no pose semantics. Never discard a nonempty or unknown property.
    if a.get('type')!='Armature' or a.get('slot')!=[] or a.get('skin')!=[]:raise ValueError('bone-only fixture required')
    d={**doc,'armature':[{k:v for k,v in a.items() if k not in ('type','slot','skin')}]}
    ir=decode(json.dumps(d).encode(),[]);bones=[]
    for b in a['bone']:
        t=b['transform'];bones.append(dict(name=b['name'],parent=b.get('parent'),x=t.get('x',0),y=t.get('y',0),angle=t.get('rotate',0)))
    rows=[]
    for scene in test['layers']:
        for t in (.125,1.25,4.5,8.75,11.5):
            layer=[]
            for s in scene['layers']:
                c=ir['clips'][s['name']];v={}
                for bone in c['translations']:
                    x,y=sample_offset(c,bone,t);v[bone]=[x,-y]
                layer.append({**s,'values':v})
            rows.append(dict(scene=scene['id'],t=t,layers=layer))
    return dict(bones=bones,rows=rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('fixture',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(build(a.fixture),indent=2)+'\n')
