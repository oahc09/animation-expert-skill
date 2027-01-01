"""Original double-joint glTF. Independent numeric expectations live in tests/pose.cpp."""
import base64
import json
from pathlib import Path
import struct

data = bytearray()
views, accessors = [], []


def add(shape, values, fmt='f', **bounds):
    content = struct.pack('<' + fmt * len(values), *values)
    views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(content)))
    data.extend(content)
    size = {'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16}[shape]
    accessors.append(dict(bufferView=len(views)-1, componentType=5126 if fmt=='f' else 5121,
                          count=len(values)//size, type=shape, **bounds))
    return len(accessors)-1


time = add('SCALAR',[0,2],min=[0],max=[2])
cubic = add('VEC3',[0,0,0, 0,0,0, 1,0,0, 0,0,0, 1,0,0, 0,0,0])
rotation = add('VEC4',[0,0,0,1, 0,0,0,-1])
scale = add('VEC3',[1,1,1, 2,2,2])
identity = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]
tip = identity.copy()
tip[12] = -1
bind = add('MAT4',tip+identity)
pos = add('VEC3',[0,0,0, 1,0,0, 0,1,0],min=[0,0,0],max=[1,1,0])
joints = add('VEC4',[0,1,0,0]*3,'B')
weights = add('VEC4',[0,1,0,0, 1,0,0,0, .5,.5,0,0])
uri = 'data:application/octet-stream;base64,' + base64.b64encode(data).decode()
doc = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[0,2])],
           buffers=[dict(byteLength=len(data),uri=uri)], bufferViews=views, accessors=accessors,
           nodes=[dict(name='root',children=[1]),dict(name='tip',translation=[1,0,0]),
                  dict(name='triangle',skin=0,mesh=0)],
           skins=[dict(joints=[1,0],inverseBindMatrices=bind)],
           meshes=[dict(primitives=[dict(attributes=dict(POSITION=pos,JOINTS_0=joints,WEIGHTS_0=weights))])],
           animations=[dict(name='reach', samplers=[
               dict(input=time,output=cubic,interpolation='CUBICSPLINE'),
               dict(input=time,output=rotation,interpolation='LINEAR'),
               dict(input=time,output=scale,interpolation='STEP')],
               channels=[dict(sampler=i,target=dict(node=node,path=path))
                         for i,(node,path) in enumerate([(0,'translation'),(1,'rotation'),(1,'scale')])])])
root = Path(__file__).parent
(root/'arm.gltf').write_text(json.dumps(doc,indent=2)+'\n',encoding='utf8')
