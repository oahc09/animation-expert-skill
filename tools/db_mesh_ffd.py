"""DragonBones 5.5 JSON, linear/held FFD tracks. No atlas, physics, constraint or binary importer."""
import argparse,bisect,json,math
from pathlib import Path
from urllib.parse import quote
from tools.db_display_lists import fields,integer,unique,track,at


def vector(xs,n=None):
    if not isinstance(xs,list) or n is not None and len(xs)!=n or any(type(x) not in (float,int) or not math.isfinite(x) for x in xs):
        raise ValueError('expected finite numeric components')
    return xs

def point(m,v,delta=False):
    a,b,c,d,x,y=m
    return [a*v[0]+c*v[1]+(0 if delta else x),b*v[0]+d*v[1]+(0 if delta else y)]

def inv(m):
    a,b,c,d,x,y=vector(m,6);det=a*d-b*c
    if abs(det)<1e-12:raise ValueError('singular bone bind pose')
    return [d/det,-b/det,-c/det,a/det,(c*y-d*x)/det,(b*x-a*y)/det]

def mesh(display,owner,boneCount):
    fields(display,'type name vertices triangles uvs weights slotPose bonePose','mesh display')
    if display.get('type')!='mesh':raise ValueError('expected mesh')
    vs=vector(display['vertices']);n=len(vs)//2
    if n<3 or len(vs)!=n*2:raise ValueError('invalid mesh vertices')
    if 'uvs' in display:vector(display['uvs'],2*n)
    triangles=display['triangles']
    if not isinstance(triangles,list) or not triangles or len(triangles)%3 or any(type(k)is not int or not 0<=k<n for k in triangles):raise ValueError('invalid triangles')
    bind=[vs[i:i+2] for i in range(0,len(vs),2)]
    I=[1,0,0,1,0,0];sp=vector(display.get('slotPose',I),6);weights=[[] for _ in bind];inverse={}
    if 'weights' in display:
        bp=vector(display['bonePose']);ws=vector(display['weights']);i=0
        if len(bp)%7:raise ValueError('bonePose records')
        for j in range(0,len(bp),7):
            k=bp[j]
            if type(k)is not int or not 0<=k<boneCount or k in inverse:raise ValueError('invalid bonePose ID')
            inverse[k]=inv(bp[j+1:j+7])
        for v,row in zip(bind,weights):
            if i>=len(ws):raise ValueError('missing influence count')
            count=integer(ws[i],1);i+=1
            if i+2*count>len(ws):raise ValueError('truncated influences')
            for _ in range(count):
                k,w=ws[i:i+2];i+=2
                if type(k)is not int or k not in inverse or w<0:raise ValueError('invalid influence')
                row.append(dict(bone=k,weight=w,point=point(inverse[k],point(sp,v))))
            if not math.isclose(sum(x['weight'] for x in row),1,abs_tol=1e-6):raise ValueError('expected normalized weights')
        if i!=len(ws):raise ValueError('trailing influences')
    elif 'slotPose' in display or 'bonePose' in display:raise ValueError('standalone bind-pose arrays not supported')
    return dict(owner=owner,bind=bind,triangles=triangles,weights=weights,slotPose=sp,inverse=inverse)

def decode_keys(frames,total,n):
    def values(k):
        data=vector(k.get('vertices',[]));j=integer(k.get('offset',0))
        if j+len(data)>2*n:raise ValueError('sparse scalar span exceeds topology')
        out=[0.]*(2*n);out[j:j+len(data)]=data
        if 'tweenEasing' in k and k['tweenEasing']!=0:raise ValueError('only linear or held FFD keys')
        return out,'tweenEasing' in k
    return track(frames,total,values,'duration offset vertices tweenEasing')

def sample(document,clip,frame,slot):
    if not math.isfinite(frame) or document.get('version')!='5.5' or len(document['armature'])!=1:raise ValueError('expected one 5.5 armature, finite frame')
    a=document['armature'][0];s=unique(a['slot'])[slot];bones=list(unique(a['bone']));parent=bones.index(s['parent'])
    c=unique(a['animation'])[clip];fields(c,'name duration playTimes slot ffd','animation');duration=integer(c['duration'],1)
    if c.get('playTimes',1)!=1:raise ValueError('only one playback; loops unsupported')
    t=max(0,min(frame,duration));k=s.get('displayIndex',0)
    timelines=unique(c.get('slot',[]))
    if slot in timelines:
        fields(timelines[slot],'name displayFrame','slot timeline')
        ks=track(timelines[slot]['displayFrame'],duration,lambda r:integer(r.get('value',0),-1),'duration value');k=at(ks,t)
    displays=unique(unique(a['skin'])['default']['slot'])[slot]['display']
    if k<0 or k>=len(displays) or displays[k] is None:return {'visible':False,'slot':slot,'frame':frame}
    raw=displays[k];name=raw['name'];owner='/'.join(quote(str(x),safe='')for x in ('default',slot,k,name))
    m=mesh(raw,owner,len(bones));n=len(m['bind'])
    tracks=[x for x in c.get('ffd',[]) if x.get('skin','default')=='default' and x['slot']==slot and x['name']==name]
    if len(tracks)>1:raise ValueError('ambiguous FFD owner')
    flat=[0.]*(n*2)
    if tracks:
        fields(tracks[0],'name skin slot frame','FFD timeline')
        rows=decode_keys(tracks[0]['frame'],duration,n);idx=bisect.bisect_right([v[0] for v in rows],t)-1
        start,(flat,linear)=rows[idx]
        if linear and idx+1<len(rows):
            end,(nxt,_)=rows[idx+1];r=(t-start)/(end-start);flat=[(1-r)*x+r*y for x,y in zip(flat,nxt)]
    offsets=[flat[i:i+2] for i in range(0,n*2,2)]
    weighted=bool(m['inverse'])
    local=[point(m['inverse'][w['bone']],point(m['slotPose'],off,True),True) for off,row in zip(offsets,m['weights']) for w in row] if weighted else offsets
    # Native AbsoluteBind expects complete coordinates; DragonBones unweighted source stores offsets.
    vals=local if weighted else [[v[0]+d[0],v[1]+d[1]]for v,d in zip(m['bind'],local)]
    return dict(visible=True,slot=slot,slotBone=parent,name=name,owner=owner,frame=frame,bind=m['bind'],triangles=m['triangles'],
                weights=m['weights'],space='InfluenceLocalDelta' if weighted else 'AbsoluteBind',sourceDeltas=local,values=vals)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('input',type=Path);ap.add_argument('--clip',required=True);ap.add_argument('--slot',required=True);ap.add_argument('--frame',type=float,required=True);ap.add_argument('--out',required=True,type=Path)
    ns=ap.parse_args()
    try:r=sample(json.loads(ns.input.read_bytes()),ns.clip,ns.frame,ns.slot)
    except (OSError,ValueError,KeyError) as exc:ap.error(str(exc))
    ns.out.parent.mkdir(parents=True,exist_ok=True);ns.out.write_text(json.dumps(r,indent=2)+'\n')
