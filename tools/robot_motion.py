"""Pinned CC0 artist-authored RobotExpressive animation, not mocap; glTF 2.0 rotations are local xyzw."""
import hashlib,json,struct
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
from tools.learned_infill import align

SHA='047f5e5fb3bb6d378bd1df16ca6137f2a596c99b3a1b5690b4020c05aaf6f319'
ROOT='https://raw.githubusercontent.com/mrdoob/three.js/6d66eb5ce55167d65df7bdc71adde915581e47dc/examples/models/gltf/RobotExpressive'
JOINTS=[55,57,60,62,17,19,37,39]
def load(path):
    b=Path(path).read_bytes()
    if hashlib.sha256(b).hexdigest()!=SHA:raise ValueError('use pinned source asset; unknown inputs are not evidence for this experiment')
    return decode(b)

def decode(b):
    if b[:4]!=b'glTF':raise ValueError('expected GLB')
    n=struct.unpack_from('<I',b,12)[0];g=json.loads(b[20:20+n]);buf=b[28+n:]
    def acc(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
        if a['componentType']!=5126 or v.get('byteStride') or 'sparse' in a:raise ValueError('expected dense float32 sample lanes')
        width={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        return np.frombuffer(buf,dtype='<f4',count=a['count']*width,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,width).astype(float)
    return g,acc

def sample(g,acc,animation,times):
    n=len(g['nodes']);f=len(times);ns=g['nodes']
    pos=np.broadcast_to([x.get('translation',[0,0,0]) for x in ns],(f,n,3)).copy().astype(float)
    rot=np.broadcast_to([x.get('rotation',[0,0,0,1]) for x in ns],(f,n,4)).copy().astype(float)
    scl=np.broadcast_to([x.get('scale',[1,1,1]) for x in ns],(f,n,3)).copy().astype(float)
    for c in animation['channels']:
        dst=c['target']['node'];lane=c['target']['path']
        if lane=='weights':continue
        s=animation['samplers'][c['sampler']]
        if s.get('interpolation','LINEAR')!='LINEAR':raise ValueError('pinned asset expects linear glTF samplers')
        t=acc(s['input'])[:,0];v=acc(s['output']);query=np.clip(times,t[0],t[-1])
        if lane=='rotation':rot[:,dst]=Slerp(t,Rotation.from_quat(v))(query).as_quat() if len(t)>1 else v[0]
        else:
            target={'translation':pos,'scale':scl}[lane]
            target[:,dst]=np.array([np.interp(query,t,col) for col in v.T]).T
    # Use the same quaternion representative as the rest key, then enforce temporal continuity.
    rot=align(rot)
    rest=np.array([x.get('rotation',[0,0,0,1]) for x in ns])
    rot*=np.where((rot[0]*rest).sum(-1)<0,-1,1)[None,:,None]
    return pos,rot,scl

def matrices(g,pose):
    p,q,s=pose;f,n,_=p.shape;global_=np.zeros((f,n,4,4))
    local=np.zeros_like(global_);local[:,:,:3,:3]=Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(f,n,3,3)*s[:,:,None,:]
    local[:,:,:3,3]=p;local[:,:,3,3]=1
    def visit(i,parent):
        global_[:,i]=local[:,i] if parent is None else global_[:,parent]@local[:,i]
        for j in g['nodes'][i].get('children',[]):visit(j,i)
    for i in g['scenes'][g.get('scene',0)]['nodes']:visit(i,None)
    return global_

def positions(g,pose):
    return matrices(g,pose)[:,:,:3,3]

def sequences(g,acc,fps=30):
    seq={}
    for a in g['animations']:
        end=max(acc(s['input'])[-1,0] for s in a['samplers'])
        ts=np.arange(int(np.floor(end*fps+1e-5))+1)/fps
        seq[a['name']]=(ts,sample(g,acc,a,ts))
    return seq

def export(source,out,g,acc,animation_name,ts,rot,keep,start,*,joints=None,edit_name='__conditional_edit'):
    """Append an editable glTF animation on the original rig; preserve every original sampler outside the gap."""
    import copy
    original=Path(source).read_bytes();jlen=struct.unpack_from('<I',original,12)[0]
    binary=bytearray(original[28+jlen:]);doc=copy.deepcopy(g)
    def accessor(array,fmt):
        vals=np.asarray(array,dtype='<f4');binary.extend(b'\0'*((-len(binary))%4));offset=len(binary);binary.extend(vals.tobytes())
        view=len(doc['bufferViews']);doc['bufferViews'].append(dict(buffer=0,byteOffset=offset,byteLength=vals.nbytes))
        idx=len(doc['accessors']);a=dict(bufferView=view,componentType=5126,count=len(vals),type=fmt)
        if fmt=='SCALAR':a.update(min=[float(vals.min())],max=[float(vals.max())])
        doc['accessors'].append(a);return idx
    a=copy.deepcopy(next(a for a in g['animations'] if a['name']==animation_name))
    a['name']+=edit_name
    for j,node in enumerate(JOINTS if joints is None else joints):
        missing=np.flatnonzero(~keep[:,j])
        if not len(missing):continue
        channel=next(c for c in a['channels'] if c['target']==dict(node=node,path='rotation'))
        old=a['samplers'][channel['sampler']];t=acc(old['input'])[:,0];r=acc(old['output'])
        l=missing[0]-1;h=missing[-1]+1;left=ts[start+l];right=ts[start+h]
        if l<0 or h>=len(keep):raise ValueError('missing locked edge')
        before=t<left-1e-7;after=t>right+1e-7
        key_t=np.concatenate((t[before],ts[start+l:start+h+1],t[after]))
        key_r=np.concatenate((r[before],rot[l:h+1,j],r[after]))
        channel['sampler']=len(a['samplers']);a['samplers'].append(dict(input=accessor(key_t,'SCALAR'),output=accessor(key_r,'VEC4'),interpolation='LINEAR'))
    doc['animations'].append(a);doc['buffers'][0]['byteLength']=len(binary)
    js=json.dumps(doc,separators=(',',':')).encode();js+=b' '*((-len(js))%4);binary.extend(b'\0'*((-len(binary))%4))
    raw=struct.pack('<4sII',b'glTF',2,28+len(js)+len(binary))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(binary),b'BIN\0')+binary
    out.write_bytes(raw)
    return a['name']
