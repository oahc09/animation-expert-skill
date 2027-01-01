"""Link a declared, weighted and unweighted 2D mesh subset using resolved attachment *keys*, not display names.

Original data is immutable. Asset geometry can be shared, deformation/sequence state belongs to the instance.
"""
from dataclasses import dataclass
import math

class AssetIssue(ValueError):
    def __init__(self,path,message):
        self.path=path
        super().__init__(f'{path}: {message}')

def _path(parent,name):return parent+'/'+str(name).replace('~','~0').replace('/','~1')
def _fields(obj,path,known):
    if not isinstance(obj,dict):raise AssetIssue(path,'object required')
    for key in obj:
        if key not in known:raise AssetIssue(_path(path,key),'outside linked mesh profile')
def _name(value,path):
    if not isinstance(value,str) or not value:raise AssetIssue(path,'name required')
    return value
def _vector(value,path):
    if not isinstance(value,list) or not all(type(n) in (int,float) and math.isfinite(n) for n in value):raise AssetIssue(path,'finite numeric list required')
    return tuple(value)

@dataclass(frozen=True)
class Geometry:
    xy:tuple
    uv:tuple
    triangles:tuple
    weights:tuple=()
    @property
    def deform_size(self):return sum(len(x)*2 for x in self.weights) if self.weights else len(self.xy)
@dataclass(frozen=True)
class Attachment:
    key:tuple
    owner:tuple
    source:tuple
    geometry:Geometry
    texture:str

def resolve(doc):
    from tools.rig_import import setup
    _fields(doc,'',{'skeleton','bones','slots','skins'})
    hdr=doc.get('skeleton',{});rig=setup({'skeleton':hdr,'bones':doc.get('bones')},'spine42',[])
    return resolve_assets(doc['skins'],doc['slots'],[v['name'] for v in doc['bones']],set(rig['world']))
def resolve_assets(skin_data,slot_data,bone_ids,available_bones):
    # This entry consumes only the named attachment section; it cannot claim to import full rig or animations.
    slots={};raw={};where={};skins=set()
    for i,slot in enumerate(slot_data):
        p=f'/slots/{i}';_fields(slot,p,{'name','bone','attachment'});key=_name(slot.get('name'),p+'/name')
        if key in slots or slot.get('bone') not in available_bones:raise AssetIssue(p,'ambiguous slot or absent bone')
        slots[key]=slot
    for i,skin in enumerate(skin_data):
        p=f'/skins/{i}';_fields(skin,p,{'name','attachments'});skinid=_name(skin.get('name'),p+'/name')
        if skinid in skins:raise AssetIssue(p+'/name','duplicate skin')
        skins.add(skinid)
        attachments=skin.get('attachments',{})
        if not isinstance(attachments,dict):raise AssetIssue(p+'/attachments','attachment map required')
        for slot,items in attachments.items():
            sp=_path(p+'/attachments',slot)
            if slot not in slots:raise AssetIssue(sp,'unknown slot')
            if not isinstance(items,dict):raise AssetIssue(sp,'attachment map required')
            for name,item in items.items():
                key=(skinid,slot,name);ap=_path(sp,name)
                if not isinstance(item,dict):raise AssetIssue(ap,'attachment object required')
                kind=item.get('type')
                linked='parent' in item
                if kind not in ('mesh','linkedmesh') or (not linked and kind=='linkedmesh'):raise AssetIssue(ap+'/type','expected ordinary or linked mesh')
                keys={'type','path','name','width','height'}|({'parent','skin','timelines'} if linked else {'uvs','vertices','triangles','hull','edges'})
                _fields(item,ap,keys);raw[key]=item;where[key]=ap
    order=[];done={}
    for start in raw:
        if start in done:continue
        seen={};chain=[];key=start
        while key not in done:
            if key in seen:
                cycle=chain[seen[key]:]+[key]
                raise AssetIssue(where[chain[-1]]+'/parent','linked cycle: '+' -> '.join('/'.join(k) for k in cycle))
            seen[key]=len(chain);chain.append(key);item=raw[key];p=where[key]
            if 'parent' not in item:break
            ancestor=(_name(item.get('skin','default'),p+'/skin'),key[1],_name(item['parent'],p+'/parent'))
            if ancestor not in raw:raise AssetIssue(p+'/parent','missing '+ '/'.join(ancestor))
            key=ancestor
        for key in reversed(chain):
            item=raw[key];p=where[key];tex=_name(item.get('path',item.get('name',key[2])),p+'/path')
            if 'parent' in item:
                parent=(item.get('skin','default'),key[1],item['parent']);policy=item.get('timelines',True)
                if type(policy) is not bool:raise AssetIssue(p+'/timelines','boolean required')
                base=done[parent];a=Attachment(key,parent if policy else key,base.source,base.geometry,tex)
            else:
                uv=_vector(item.get('uvs'),p+'/uvs');xy=_vector(item.get('vertices'),p+'/vertices');tri=_vector(item.get('triangles'),p+'/triangles')
                if len(uv)<6 or len(uv)%2:raise AssetIssue(p+'/uvs','expected at least 3 UV pairs')
                weights=[]
                if len(xy)!=len(uv):
                    k=0
                    for _ in range(len(uv)//2):
                        if k>=len(xy):raise AssetIssue(p+'/vertices','missing vertex weights')
                        n=xy[k];k+=1
                        if type(n)is not int or n<1 or k+4*n>len(xy):raise AssetIssue(p+'/vertices','bad influence count')
                        row=[]
                        for _ in range(n):
                            bone,x,y,w=xy[k:k+4];k+=4
                            if type(bone)is not int or not 0<=bone<len(bone_ids) or w<0:raise AssetIssue(p+'/vertices','invalid bone or weight')
                            row.append((bone_ids[bone],x,y,w))
                        weights.append(tuple(row))
                    if k!=len(xy):raise AssetIssue(p+'/vertices','extra influence data')
                    xy=()
                for prop in ('width','height'):
                    if prop in item and (type(item[prop]) not in (float,int) or not math.isfinite(item[prop])):raise AssetIssue(p+'/'+prop,'invalid metadata')
                if 'edges' in item and (not isinstance(item['edges'],list) or any(type(i)is not int or not 0<=i<len(uv) for i in item['edges'])):raise AssetIssue(p+'/edges','invalid authored edge data')
                if not tri or len(tri)%3 or any(type(i)is not int or not 0<=i<len(uv)//2 for i in tri):raise AssetIssue(p+'/triangles','invalid authored triangle index')
                if 'hull' in item and (type(item['hull'])is not int or not 0<=item['hull']<=len(uv)//2):raise AssetIssue(p+'/hull','invalid hull count')
                a=Attachment(key,key,key,Geometry(xy,uv,tri,tuple(weights)),tex)
            done[key]=a;order.append(key)
    return done,order

class Slot:
    def __init__(self):self.attachment=None;self.offset=();self.sequence=-1
    def select(self,new):
        if new is self.attachment:return
        if new is None or self.attachment is None or self.attachment.owner!=new.owner or self.attachment.geometry is not new.geometry:self.offset=()
        self.sequence=-1;self.attachment=new
    def deform(self,xy):
        if self.attachment is None or len(xy)!=self.attachment.geometry.deform_size or not all(math.isfinite(n) for n in xy):raise ValueError('deformation topology mismatch')
        self.offset=tuple(xy)
    def positions(self,bones=None):
        if self.attachment is None:return ()
        g=self.attachment.geometry
        if g.weights:
            if bones is None:raise ValueError('world bone matrices required')
            j=0;pos=[]
            for group in g.weights:
                X=Y=0.
                for name,x,y,w in group:
                    if self.offset:x+=self.offset[j];y+=self.offset[j+1]
                    j+=2
                    a,b,c,d,tx,ty=bones[name]
                    X+=w*(a*x+b*y+tx);Y+=w*(c*x+d*y+ty)
                pos.extend([X,Y])
            return tuple(pos)
        a=g.xy
        return tuple(v+d for v,d in zip(a,self.offset)) if self.offset else a

class SlotTimeline:
    """Authored discrete (not interpolated) poses: immutable asset keys; integer microseconds.

    Each timestamp is atomic: attachment ownership, then optional deformation, then draw order.
    Backward seeks restart from setup so stale sequence/offset state cannot cross a skipped key.
    """
    def __init__(self,assets,setup,frames):
        self.assets=assets;self.setup=tuple(setup.items());self.frames=[]
        previous=-1;names=set(setup)
        for i,frame in enumerate(frames):
            p=f'/frames/{i}';_fields(frame,p,{'timeUs','attachments','offsets','drawOrder'});t=frame.get('timeUs')
            if type(t)is not int or t<=previous:raise AssetIssue(p+'/timeUs','strictly increasing nonnegative clock required')
            previous=t;repl={};off={}
            for name,key in frame.get('attachments',{}).items():
                if name not in names or (key is not None and (not isinstance(key,list) or len(key)!=3 or key[1]!=name or tuple(key) not in assets)):raise AssetIssue(_path(p+'/attachments',name),'unknown attachment for layer')
                repl[name]=tuple(key) if key else None
            for name,v in frame.get('offsets',{}).items():
                if name not in names:raise AssetIssue(_path(p+'/offsets',name),'unknown layer')
                off[name]=_vector(v,_path(p+'/offsets',name))
            order=tuple(frame['drawOrder']) if 'drawOrder'in frame else None
            if order is not None and (len(order)!=len(names) or set(order)!=names):raise AssetIssue(p+'/drawOrder','expected each layer once')
            self.frames.append((t,repl,off,order))
        for name,key in self.setup:
            if key is not None and (tuple(key) not in assets or key[1]!=name):raise AssetIssue(_path('/setup',name),'unknown attachment for layer')
        self.reset()
        for f in self.frames:self._apply(f)
        self.reset()
    def reset(self):
        self.layers={k:Slot() for k,_ in self.setup};self.order=tuple(self.layers);self.index=0;self.time=-1
        for name,key in self.setup:self.layers[name].select(self.assets[tuple(key)] if key else None)
    def _apply(self,frame):
        _,repl,off,order=frame
        for key,a in repl.items():self.layers[key].select(self.assets[a] if a else None)
        for key,xy in off.items():self.layers[key].deform(xy)
        if order is not None:self.order=order
    def seek(self,time):
        if type(time)is not int or time<0:raise ValueError('nonnegative integer microseconds required')
        if time<self.time:self.reset()
        while self.index<len(self.frames) and self.frames[self.index][0]<=time:
            self._apply(self.frames[self.index]);self.index+=1
        self.time=time
        return {k:None if (s:=self.layers[k]).attachment is None else {'attachment':s.attachment.key,'owner':s.attachment.owner,'offsets':s.offset} for k in self.order}

def cli():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scene',type=Path);p.add_argument('--at-us',type=int,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    if args.scene.resolve()==args.out.resolve():raise ValueError('choose a separate output')
    scene=json.loads(args.scene.read_bytes());assets,_=resolve(scene['asset']);player=SlotTimeline(assets,scene['setup'],scene['frames'])
    result=player.seek(args.at_us);args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps({'timeUs':args.at_us,'drawOrder':list(player.order),'slots':result},indent=2)+'\n')
if __name__=='__main__':cli()
