"""Small, deterministic software reference for the pinned colored glTF. Orthographic painter, no PBR claim."""
import hashlib,json,struct
import cv2
import numpy as np
from tools import robot_motion as robot


def decode_weights(values):
    """The reference renderer needs affine (partition-of-unity) skin weights, including on malformed positive floats."""
    w=np.asarray(values,float)
    if w.ndim!=2 or w.shape[1]!=4 or not np.isfinite(w).all() or np.any(w<0):raise ValueError('invalid skin weights')
    total=w.sum(1)
    if np.any(total<=1e-12):raise ValueError('empty skin weight row')
    return w/total[:,None],dict(rows=len(w),correctedRows=int(np.count_nonzero(abs(total-1)>1e-5)),rawMin=float(total.min()),rawMax=float(total.max()))

class RobotRaster:
    def __init__(self,path,w=240,h=220):
        raw=path.read_bytes();self.g,self.acc=robot.load(path);g=self.g
        jlen=struct.unpack_from('<I',raw,12)[0];binary=raw[28+jlen:];self.w=w;self.h=h
        def data(i):
            a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
            widths={'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16}
            dtype={5126:'<f4',5123:'<u2',5121:'u1',5125:'<u4'}[a['componentType']]
            width=widths[a['type']];n=a['count'];size=np.dtype(dtype).itemsize
            return np.ndarray((n,width),dtype,buffer=binary,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',size*width),size)).copy()
        self.weightStats=[];self.seq=robot.sequences(g,self.acc);self.pr=[];off=0
        self.mm={name:robot.matrices(g,pose) for name,(_,pose) in self.seq.items()}
        self.morph={}
        for a in g['animations']:
            for c in a['channels']:
                if c['target']['path']!='weights':continue
                s=a['samplers'][c['sampler']];times=self.acc(s['input'])[:,0];weights=self.acc(s['output']).reshape(len(times),-1)
                new=self.seq[a['name']][0];self.morph[(a['name'],c['target']['node'])]=np.array([np.interp(new,times,col) for col in weights.T]).T
        for n,node in enumerate(g['nodes']):
            if 'mesh' not in node:continue
            for pr in g['meshes'][node['mesh']]['primitives']:
                if pr.get('mode',4)!=4:raise ValueError('triangles required')
                attrs=pr['attributes'];p=data(attrs['POSITION']).astype(float)
                tris=data(pr['indices']).reshape(-1,3);mat=g['materials'][pr['material']]['pbrMetallicRoughness']['baseColorFactor'][:3]
                skin=None
                if 'skin' in node:
                    sk=g['skins'][node['skin']];inv=data(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
                    weights,stats=decode_weights(data(attrs['WEIGHTS_0']));self.weightStats.append(dict(node=n,**stats))
                    skin=(sk['joints'],inv,data(attrs['JOINTS_0']).astype(int),weights)
                morph=[(data(t['POSITION']) if 'POSITION' in t else np.zeros_like(p)) for t in pr.get('targets',[])]
                self.pr.append((n,p,tris,np.array(mat),skin,morph,np.arange(off,off+len(tris),dtype=np.int32)));off+=len(tris)
        self.eye=np.array([.48,.13,.867]);self.eye/=np.linalg.norm(self.eye)
        self.right=np.cross([0,1,0],self.eye);self.right/=np.linalg.norm(self.right);self.up=np.cross(self.eye,self.right)
    def frame(self,clip,f,boundsOnly=False,camera=None):
        M=self.mm[clip][f];tri=[];world=[];colors=[];ids=[];boxes=[]
        for n,p0,t,color,skin,morph,index in self.pr:
            p=p0
            if morph:
                curve=self.morph.get((clip,n)); weights=curve[f] if curve is not None else self.g['meshes'][self.g['nodes'][n]['mesh']].get('weights',[0.]*len(morph))
                p=p0+np.tensordot(weights,np.array(morph),axes=1)
            if skin:
                joints,inv,indices,weights=skin
                m=(M[joints]@inv)[indices];a=np.einsum('nikl,ni->nkl',m,weights)
                pos=np.einsum('nij,nj->ni',a[:,:3,:3],p)+a[:,:3,3]
            else:pos=p@M[n,:3,:3].T+M[n,:3,3]
            px=pos@self.right;py=-(pos@self.up)
            if boundsOnly:
                boxes.append([px.min(),py.min(),px.max(),py.max()]);continue
            scale,offx,offy=camera or (27,self.w/2,self.h-18)
            points=pos[t];normal=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
            normal/=np.maximum(1e-12,np.linalg.norm(normal,axis=1))[:,None]
            light=np.array([-.38,.76,.53]);sh=.38+.62*np.maximum(0,normal@light)
            colors.append((255*np.clip(sh[:,None]*color,0,1)**(1/2.2)).astype('uint8'))
            world.append(points.mean(1)@self.eye);ids.append(index)
            xy=np.column_stack((px*scale+offx,py*scale+offy))
            tri.append(np.rint(xy[t]*16).astype('int32'))
        if boundsOnly:
            a=np.array(boxes);return [*a[:,:2].min(0),*a[:,2:].max(0)]
        t=np.concatenate(tri);z=np.concatenate(world);cs=np.concatenate(colors);ids=np.concatenate(ids)
        image=np.zeros((self.h,self.w,3),'uint8');image[:]=[22,40,52];image[::12,:]=[26,45,56];image[:,::12]=[26,45,56]
        # Identical camera/grid for all methods. IDs are used for a coverage diagnostic, never as model input.
        face=np.full((self.h,self.w),-1,'int32')
        for i in np.argsort(z,kind='stable'):
            cv2.fillConvexPoly(image,t[i],tuple(map(int,cs[i])),shift=4)
            cv2.fillConvexPoly(face,t[i],int(ids[i]),shift=4)
        return image,face
