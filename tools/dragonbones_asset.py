"""Authored DragonBones 5.5 JSON/DBDT subset: setup plus non-looping bone translation.

Source semantics: DragonBones/DragonBonesJS@07615912, BinaryDataParser (word offsets),
ObjectDataParser (frame records), core/DragonBones (type and offset constants).
No SDK code or binary assets are embedded. All times in returned tracks are source frames.
"""
import bisect
import json
import math
import struct
from tools.rig_import import InputError, keys, number, setup, ident

LIMIT=16*1024*1024
ELEMENTS=('h','f','h','f','h','H','h')

def integer(value,path,lower=0):
    if type(value) is not int or value<lower:
        raise InputError(path,'expected integer ≥ '+str(lower))
    return value

def views(raw):
    if len(raw)<12: raise InputError('/DBDT','incomplete fixed header')
    end=12+struct.unpack_from('<I',raw,8)[0]
    if not 12<end<=len(raw):raise InputError('/DBDT/header','header length outside input')
    hdr=json.loads(raw[12:end]); offs=hdr.get('offset') if isinstance(hdr,dict) else None
    if not isinstance(offs,list) or len(offs) not in (12,14):raise InputError('/offset','expected six or seven byte ranges')
    out=[]
    for i,(at,size) in enumerate(zip(offs[::2],offs[1::2])):
        path=f'/offset/{2*i}';integer(at,path);integer(size,path)
        fmt=ELEMENTS[i];stride=struct.calcsize('<'+fmt)
        if (end+at)%stride or size%stride or at+size>len(raw)-end:raise InputError(path,'range outside section or not element-aligned')
        out.append((memoryview(raw)[end+at:end+at+size],fmt,stride))
    return hdr,out

def item(section,index,path):
    data,fmt,stride=section
    if type(index) is not int or index<0 or index>=len(data)//stride:raise InputError(path,'element index outside section')
    return struct.unpack_from('<'+fmt,data,index*stride)[0]

def finish(track,duration,path):
    if not track or track[0][0]!=0 or any(x[0]>=y[0] for x,y in zip(track,track[1:])) or track[-1][0]>=duration:
        raise InputError(path,'positions must increase from zero and end before duration')
    return track

def bezier_samples(points,duration,path):
    """5.5 omitted-endpoint cubic: the source stores a quantized LUT before interpolation."""
    if not isinstance(points,list) or len(points)!=4 or any(type(x) not in (float,int) or not math.isfinite(x) for x in points):
        raise InputError(path,'expected one finite normalized-time cubic with four control values')
    x1,y1,x2,y2=points
    if not 0<=x1<=x2<=1 or duration>8192:raise InputError(path,'unsupported nonmonotone controls or curve budget')
    def axis(t,c1,c2):
        u=1-t;return t*(3*u*u*c1+t*(3*u*c2+t))
    table=[]
    for i in range(1,duration+2):
        target=i/(duration+2);lo,hi=0.,1.
        # The input format quantizes control-time inversion to a fixed source precision.
        while hi-lo>1e-4:
            t=(lo+hi)/2
            if axis(t,x1,x2)<target:lo=t
            else:hi=t
        n=math.floor(axis(t,y1,y2)*10000+.5)
        if not -32768<=n<=32767:raise InputError(path,'source int16 curve range exceeded')
        table.append(n)
    return ['samples',table]

def easing_json(k,frame_count,path):
    if 'curve' in k:return bezier_samples(k['curve'],frame_count,path+'/curve')
    v=k.get('tweenEasing',-2)
    if type(v) not in (int,float) or not math.isfinite(v) or (v!=-2 and not -1<=v<=2):raise InputError(path+'/tweenEasing','expected -2 (hold) or a value in [-1,2]')
    if v==-2:return 'hold'
    if v==0:return 'linear'
    flavor,weight=('in',-v) if v<0 else ('out',v) if v<=1 else ('inout',v-1)
    return [flavor,math.floor(weight*100+.5)]

def remap(v,mode):
    if mode=='linear':return v
    if mode=='hold':return 0.
    kind,arg=mode
    if kind=='samples':
        col=v*(len(arg)+1);idx=min(math.floor(col),len(arg));t=col-idx
        left=arg[idx-1] if idx else 0;right=arg[idx] if idx<len(arg) else 10000
        return (left+(right-left)*t)/10000
    target={'in':lambda:v*v,'out':lambda:1-(1-v)**2,'inout':lambda:(1-math.cos(math.pi*v))/2}[kind]()
    return v+(target-v)*(arg/100)

def binary_track(arr,offset,bases,duration,path):
    fval,frames,tl=arr[3:6]
    rd=lambda idx:item(tl,offset+idx,path)
    scale,delay,count,width,valbase=[rd(i) for i in range(5)]
    if (scale,delay,width)!=(100,0,2) or not 1<=count<=duration:raise InputError(path,'only unscaled two-value translation tracks supported')
    out=[]
    for i in range(count):
        at=bases[2]+rd(5+i);pos=item(frames,at,path);mode=item(frames,at+1,path)
        if mode in (0,1):kind='linear' if mode else 'hold'
        elif mode in (3,4,5):
            strength=item(frames,at+2,path)
            if not 0<=strength<=100:raise InputError(path,'unsupported source tween strength')
            kind=[{3:'in',4:'out',5:'inout'}[mode],strength]
        elif mode==2:
            count=item(frames,at+2,path)
            if not 1<=count<=8193:raise InputError(path,'requires positive omitted-endpoint curve samples')
            kind=['samples',[item(frames,at+3+j,path) for j in range(count)]]
        else:raise InputError(path,'unsupported translation tween type')
        x,y=(item(fval,bases[1]+valbase+2*i+j,path) for j in (0,1))
        if not math.isfinite(x) or not math.isfinite(y):raise InputError(path,'nonfinite key')
        out.append([pos,x,-y,kind])
    return finish(out,duration,path)

def json_track(frames,duration,path,rows):
    if not isinstance(frames,list) or not frames:raise InputError(path,'expected translation keys')
    out=[];pos=0
    for i,k in enumerate(frames):
        p=f'{path}/{i}';keys(k,p,{x:'converted' for x in ['duration','x','y','tweenEasing','curve']},rows)
        frame_count=integer(k.get('duration',1),p+'/duration',1)
        out.append([pos,number(k,'x',0,p),-number(k,'y',0,p),easing_json(k,frame_count,p)])
        pos+=frame_count
    if pos!=duration:raise InputError(path,'key durations must cover the authored animation')
    return finish(out,duration,path)

def decode(raw,rows):
    if not 0<len(raw)<=LIMIT:raise InputError('/','asset outside 16MiB import budget')
    is_binary=raw.startswith(b'DBDT')
    doc,arr=views(raw) if is_binary else (json.loads(raw),None)
    if not isinstance(doc,dict):raise InputError('/','expected object')
    d=dict(doc)
    if is_binary:d.pop('offset');rows.append({'path':'/offset','status':'converted'})
    fps=d.pop('frameRate',24)
    if 'frameRate' in doc:rows.append({'path':'/frameRate','status':'exact'})
    arms=d.get('armature')
    if not isinstance(arms,list) or len(arms)!=1 or not isinstance(arms[0],dict):raise InputError('/armature','exactly one armature required')
    arm=dict(arms[0]);clips=arm.pop('animation',[])
    if 'animation' in arms[0]:rows.append({'path':'/armature/0/animation','status':'converted'})
    if 'frameRate' in arm:
        fps=arm.pop('frameRate');rows.append({'path':'/armature/0/frameRate','status':'exact'})
    integer(fps,'/frameRate',1);d['armature']=[arm];ir=setup(d,'dragonbones',rows)
    if not isinstance(clips,list):raise InputError('/armature/0/animation','expected animations')
    ir['clips']={}
    for i,clip in enumerate(clips):
        p=f'/armature/0/animation/{i}';allowed={x:'converted' for x in ['name','duration','playTimes','bone']}
        if is_binary:allowed['offset']='converted'
        else:allowed['frame']='converted'
        keys(clip,p,allowed,rows);name=ident(clip,'name',p)
        if name in ir['clips']:raise InputError(p+'/name','duplicate animation name')
        duration=integer(clip.get('duration'),p+'/duration',1)
        loops=integer(clip.get('playTimes',1),p+'/playTimes')
        if is_binary and loops!=1:raise InputError(p+'/playTimes','loop-event metadata not supported in binary profile')
        tracks={}
        if is_binary:
            bases=clip.get('offset')
            if not isinstance(bases,list) or len(bases)!=3:raise InputError(p+'/offset','expected three relative array bases')
            for j,x in enumerate(bases):integer(x,f'{p}/offset/{j}')
            bones=clip.get('bone')
            if not isinstance(bones,dict):raise InputError(p+'/bone','expected bone timeline references')
            for bone,pair in bones.items():
                bp=f'{p}/bone/{bone}'
                if bone not in ir['world'] or not isinstance(pair,list) or len(pair)!=2 or pair[0]!=11:raise InputError(bp,'unresolved bone or unsupported timeline')
                tracks[bone]=binary_track(arr,integer(pair[1],bp),bases,duration,bp)
        else:
            bones=clip.get('bone')
            if not isinstance(bones,list):raise InputError(p+'/bone','expected bone timelines')
            for j,track in enumerate(bones):
                bp=f'{p}/bone/{j}';keys(track,bp,{'name':'exact','translateFrame':'converted'},rows);bone=ident(track,'name',bp)
                if bone in tracks or bone not in ir['world']:raise InputError(bp,'duplicate or unknown bone track')
                tracks[bone]=json_track(track.get('translateFrame'),duration,bp+'/translateFrame',rows)
        ir['clips'][name]={'fps':fps,'frames':duration,'translations':tracks}
        if not is_binary and ('frame' in clip or loops!=1):
            from tools.source_frame_events import parse_frames
            ir['clips'][name].update(playTimes=loops,events=parse_frames(clip['frame'],duration,p+'/frame',rows) if 'frame' in clip else [])
    return ir

def sample_offset(clip,bone,at):
    """Local Y-up translation additive to setup; non-looping end holds the final key."""
    if not math.isfinite(at):raise ValueError('nonfinite sample time')
    track=clip['translations'].get(bone)
    if not track:return (0.,0.)
    t=min(clip['frames'],max(0,at));j=bisect.bisect_right([k[0] for k in track],t)-1
    a=track[j]
    if j+1==len(track) or a[3]=='hold':return tuple(a[1:3])
    b=track[j+1];v=remap((t-a[0])/(b[0]-a[0]),a[3]);return tuple(a[k]+(b[k]-a[k])*v for k in (1,2))
