"""Clean-room logical subset of DragonBones 5.5 JSON. Retains hidden slots and display-list identity.
Reads authored images, per-slot display steps and zOrder moves, not geometry, atlas pixels or arbitrary timelines.
"""
import bisect
import math
from dataclasses import dataclass
from urllib.parse import quote

def fail(message):raise ValueError(message)
def fields(row,allowed,path):
    if not isinstance(row,dict):fail(path+': expected object')
    unknown=set(row)-set(allowed.split())
    if unknown:fail(path+': unsupported fields '+','.join(sorted(unknown)))
def array(x,path):
    if not isinstance(x,list):fail(path+': expected list')
    return x
def ident(x):
    if not isinstance(x,str) or not x:fail('expected nonempty ID')
    return x
def integer(x,lo=0):
    if type(x) is not int or x<lo:fail('invalid index or duration')
    return x
def unique(rows,key='name'):
    result={}
    for r in array(rows,'records'):
        name=ident(r[key])
        if name in result:fail('duplicate identity '+name)
        result[name]=r
    return result
def permutation(count,moves):
    if len(moves)%2:fail('incomplete slot move')
    fixed={};moved=set();last=-1
    for slot,shift in zip(moves[::2],moves[1::2]):
        integer(slot)
        if type(shift)is not int or slot<=last or not 0<=slot<count or not 0<=slot+shift<count or slot+shift in fixed:fail('invalid delta draw order')
        last=slot;moved.add(slot);fixed[slot+shift]=slot
    residual=iter(i for i in range(count) if i not in moved)
    return [fixed[i] if i in fixed else next(residual) for i in range(count)]
def track(keys,duration,value,allowed):
    rows=[];t=0
    for k in array(keys,'keys'):
        fields(k,allowed,'key');rows.append((t,value(k)));t+=integer(k.get('duration',1),1)
    if t!=duration:fail('discrete keys do not span clip')
    return rows
def at(rows,t):
    return rows[bisect.bisect_right([r[0] for r in rows],t)-1][1]
@dataclass
class Slots:
    names:list
    setup:list
    skins:dict
    tracks:dict
    order:list
    duration:int
    def sample(self,frame,skins=(),exclude=(),override=False):
        if not math.isfinite(frame):fail('finite frames only')
        if any(k not in self.names for k in exclude):fail('unknown excluded slot')
        t=min(self.duration,max(0,frame));base=self.skins['default'];lists=dict(base)
        idx={n:(self.setup[i] if n in base else -1) for i,n in enumerate(self.names)}
        idx.update({k:at(keys,t) for k,keys in self.tracks.items()})
        for key in skins:
            if key not in self.skins:fail('unknown skin '+key)
            skin=self.skins[key]
            for n in self.names:
                if n in exclude:continue
                chosen=skin.get(n,base.get(n))
                if chosen is not None:lists[n]=chosen
                elif override:lists.pop(n,None)
        order=at(self.order,t);rows=[];attachments={};visibility={}
        for i in order:
            n=self.names[i];raw=lists.get(n,[]);k=idx[n]
            # Names are diagnostic labels. Runtime IDs include originating skin, slot and index.
            cur=raw[k] if 0<=k<len(raw) else None
            rows.append(dict(slot=n,index=k,raw=[r[1] if r is not None else None for r in raw],visible=cur[1] if cur else None))
            visibility[n]=cur is not None;attachments[n]=cur[0] if cur else ''
        return dict(setupOrder=self.names,logicalSlots=rows,frame=frame,runtimeSlotFrame=dict(drawOrder=order,attachments=attachments,visibility=visibility))
def compile_slots(doc,clip):
    fields(doc,'version compatibleVersion name frameRate armature','root')
    if doc.get('version')!='5.5' or len(array(doc.get('armature'),'armature'))!=1:fail('expects one v5.5 armature')
    a=doc['armature'][0];fields(a,'name type frameRate bone slot skin animation','armature')
    bones=unique(a['bone']);slots=unique(a['slot']);names=list(slots);setup=[]
    for n,s in slots.items():
        fields(s,'name parent displayIndex','slot')
        if s['parent'] not in bones:fail('missing parent '+n)
        setup.append(integer(s.get('displayIndex',0),-1))
    skins={}
    for k,s in unique(a['skin']).items():
        fields(s,'name slot','skin');values={}
        for n,v in unique(s['slot']).items():
            fields(v,'name display','skin/slot')
            if n not in slots:fail('unknown slot '+n)
            arr=[]
            for i,d in enumerate(array(v['display'],'display')):
                if d is None:arr.append(None);continue
                fields(d,'name path type','display')
                if d.get('type','image') not in ('image',0):fail('non-image display unsupported')
                name=ident(d['name']);parts=[k,n,str(i),name]
                arr.append(('/'.join(quote(x,safe='') for x in parts),name))
            values[n]=arr
        skins[k]=values
    if 'default' not in skins:fail('expected default skin')
    c=unique(a['animation'])[clip];fields(c,'name duration playTimes slot zOrder','animation')
    if c.get('playTimes',1)!=1:fail('only non-looping clips')
    duration=integer(c['duration'],1);tracks={}
    for n,r in unique(c.get('slot',[])).items():
        fields(r,'name displayFrame','slot track')
        if n not in slots:fail('unknown animated slot')
        tracks[n]=track(r['displayFrame'],duration,lambda x:integer(x.get('value',x.get('displayIndex',0)),-1),'duration value displayIndex')
    zo=c.get('zOrder',{'frame':[{'duration':duration}]});fields(zo,'frame','zOrder')
    order=track(zo['frame'],duration,lambda r:permutation(len(names),array(r.get('zOrder',[]),'moves')),'duration zOrder')
    return Slots(names,setup,skins,tracks,order,duration)
