"""Replay named DragonBones 5.5 JSON frame markers as data only, never script or audio.
Timing uses exact integer source frames with explicit finite versus infinite playback.
"""
import bisect
import json
from pathlib import Path
from tools.rig_import import InputError, keys

def parse_frames(frames,duration,path,coverage):
    if not isinstance(frames,list) or not frames:raise InputError(path,'expected nonempty frame list')
    result=[];at=0
    for i,key in enumerate(frames):
        sub=f'{path}/{i}';keys(key,sub,{'duration':'exact','event':'exact'},coverage)
        span=key.get('duration',1)
        if type(span) is not int or span<1:raise InputError(sub+'/duration','positive frame count required')
        if 'event' in key:
            name=key['event']
            if not isinstance(name,str) or not name.strip():raise InputError(sub+'/event','expected frame-event name')
            result.append({'frame':at,'name':name})
        at+=span
    if at!=duration:raise InputError(path,'frame durations must cover the timeline')
    return result

class EventTrack:
    """Immutable marks. forward (a,b], reverse [b,a); explicit zero-time startup and silent seeks."""
    def __init__(self,duration,markers,loops):
        if type(duration) is not int or duration<1 or type(loops) is not int or loops<0:raise ValueError('integer duration and loops required')
        if any(type(m.get('frame')) is not int or not 0<=m['frame']<duration or not isinstance(m.get('name'),str) or not m['name'].strip() for m in markers):raise ValueError('invalid named event')
        self.duration=duration;self.loops=loops;self.keys=tuple(sorted(((m['frame'],i,m['name']) for i,m in enumerate(markers))))
        self.pos=tuple(t for t,_,_ in self.keys)
    def _clamp(self,t):
        if type(t) is not int:raise ValueError('exact integer source frames required')
        return max(0,t) if self.loops==0 else min(max(0,t),self.loops*self.duration)
    def _rank(self,t,after):
        if t<0:return 0
        cycle,local=divmod(t,self.duration)
        if self.loops and cycle>=self.loops:return len(self.pos)*self.loops
        return cycle*len(self.pos)+(bisect.bisect_right if after else bisect.bisect_left)(self.pos,local)
    def events(self,start,end,limit=256,*,silent=False,reverse=True,policy='complete'):
        if type(limit) is not int or not 0<=limit<=65536:raise ValueError('invalid return budget')
        if policy not in ('complete','source-small-step'):raise ValueError('unknown traversal policy')
        a,b=self._clamp(start),self._clamp(end)
        if silent or a==b or not reverse and a>b:return {'status':'OK','count':0,'events':[]}
        # The live reference can coalesce full cycles inside a very large delta; do not present complete replay as source-equivalent.
        if policy=='source-small-step' and abs(b-a)>=self.duration:return {'status':'SUBSTEP_REQUIRED','count':None,'events':[]}
        fwd=b>a;low,high=(self._rank(a,True),self._rank(b,True)) if fwd else (self._rank(b,False),self._rank(a,False))
        events=[]
        for i in range(min(limit,high-low)):
            rank=(low+i) if fwd else (high-1-i)
            cycle,key=divmod(rank,len(self.keys));mark,_,name=self.keys[key]
            events.append(dict(at=cycle*self.duration+mark,name=name))
        return {'status':'OK' if high-low<=limit else 'TRUNCATED','count':high-low,'events':events}
    def startup(self,limit=256):
        # Optional caller policy: initial zero markers reported once by caller, not synthesized for zero-delta updates.
        if type(limit) is not int or not 0<=limit<=65536:raise ValueError('invalid return budget')
        n=bisect.bisect_right(self.pos,0);return {'status':'OK' if n<=limit else 'TRUNCATED','count':n,'events':[dict(at=0,name=k[2]) for k in self.keys[:min(n,limit)]]}

def run(path,clip,start,end,policy,limit):
    from tools.dragonbones_asset import decode
    c=decode(path.read_bytes(),[])['clips'][clip]
    return EventTrack(c['frames'],c.get('events',[]),c.get('playTimes',1)).events(start,end,limit,policy=policy)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('file',type=Path);p.add_argument('clip');p.add_argument('start',type=int);p.add_argument('end',type=int);p.add_argument('--policy',choices=['complete','source-small-step'],default='complete');p.add_argument('--limit',type=int,default=256)
    a=p.parse_args();print(json.dumps(run(a.file,a.clip,a.start,a.end,a.policy,a.limit),ensure_ascii=False))
