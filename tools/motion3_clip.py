"""Independent offline sampler for Cubism motion3 scalar curves (not the proprietary model runtime).

Model parameter bounds come from an authorized host, NOT the motion: losing that distinction silently
turns the author's animation extrema into invalid model limits. Callers provide the envelope weight.
"""
from bisect import bisect_right
from dataclasses import dataclass
from math import isfinite, fmod

def _number(x):
    if not isinstance(x,(int,float)) or isinstance(x,bool) or not isfinite(x):
        raise ValueError('finite scalar required')
    return float(x)

def cubic(a,b,c,d,u):
    v=1-u
    return v*v*v*a+3*v*v*u*b+3*v*u*u*c+u*u*u*d

@dataclass(frozen=True)
class Curve:
    key: tuple
    first: tuple
    segments: tuple
    ends: tuple
    restricted: bool
    def sample(self,seconds):
        t=_number(seconds)
        if t<self.first[0]:return self.first[1]
        i=bisect_right(self.ends,t)
        if i==len(self.segments):return self.segments[-1][-1][1] if i else self.first[1]
        kind,p0,handles,p1=self.segments[i]
        if kind==2:return p0[1]
        if kind==3:return p1[1]
        phase=max(0,min(1,(t-p0[0])/(p1[0]-p0[0])))
        if kind==0:return p0[1]+phase*(p1[1]-p0[1])
        if not self.restricted:
            lo,hi=0.,1.
            for _ in range(52):
                mid=(lo+hi)*.5
                if cubic(p0[0],handles[0][0],handles[1][0],p1[0],mid)<t:lo=mid
                else:hi=mid
            phase=(lo+hi)*.5
        return cubic(p0[1],handles[0][1],handles[1][1],p1[1],phase)

def compile_clip(doc):
    meta=doc.get('Meta',{});restricted=meta.get('AreBeziersRestricted',False)
    if doc.get('Version')!=3 or not isinstance(restricted,bool):raise ValueError('expected motion3 scalar profile')
    total_segments=total_points=0;out={};duration=_number(meta['Duration'])
    if duration<=0:raise ValueError('positive duration required')
    for raw in doc['Curves']:
        key=(raw.get('Target'),raw.get('Id'));values=raw.get('Segments',[])
        if key[0] not in ('Parameter','Model','PartOpacity') or not isinstance(key[1],str) or not key[1] or key in out:raise ValueError('invalid or duplicate curve target')
        if len(values)<2:raise ValueError('missing initial point')
        p=first=tuple(map(_number,values[:2]));i=2;blocks=[];total_points+=1
        while i<len(values):
            kind=values[i];i+=1
            if type(kind) is not int or kind not in (0,1,2,3):raise ValueError('unsupported segment type')
            count=3 if kind==1 else 1
            if i+2*count>len(values):raise ValueError('incomplete segment')
            pts=[tuple(map(_number,values[i+2*k:i+2*k+2])) for k in range(count)];i+=2*count;end=pts[-1]
            if end[0]<=p[0] or end[0]>duration+1e-6:raise ValueError('invalid time interval')
            if kind==1 and not restricted and not p[0]<=pts[0][0]<=pts[1][0]<=end[0]:raise ValueError('non-monotone time controls outside profile')
            blocks.append((kind,p,tuple(pts[:-1]),end));p=end;total_segments+=1;total_points+=count
        out[key]=Curve(key,first,tuple(blocks),tuple(v[-1][0] for v in blocks),restricted)
    if (len(out),total_segments,total_points)!=(meta['CurveCount'],meta['TotalSegmentCount'],meta['TotalPointCount']):raise ValueError('authored counts disagree')
    return out

def constrain(value,low,high,repeat=False):
    val,lo,hi=map(_number,(value,low,high))
    if hi<lo:raise ValueError('inverted model parameter limits')
    if not repeat or hi==lo:return max(lo,min(hi,val))
    if val>hi:return lo+fmod(val-hi,hi-lo)
    if val<lo:return hi-fmod(lo-val,hi-lo)
    return val

def write_parameter(old,requested,weight,low,high,*,repeat=False,mode='direct'):
    old,requested,weight=map(_number,(old,requested,weight))
    if not 0<=weight<=1:raise ValueError('invalid envelope')
    limit=lambda x:constrain(x,low,high,repeat)
    if mode=='direct':return old+(limit(requested)-old)*weight
    if mode=='motion':
        # The motion envelope blends *before* the ordinary value clamp. Repeating targets pre-wrap.
        goal=limit(requested) if repeat else requested
        return limit(old+(goal-old)*weight)
    raise ValueError('unsupported write mode')

def sample_parameters(clip,t,model,weight):
    values={};unbound=[];unapplied=[]
    for (target,k),curve in clip.items():
        if target!='Parameter':
            unapplied.append([target,k]);continue
        if k not in model:
            unbound.append(k);continue
        host=model[k]
        values[k]=write_parameter(host['value'],curve.sample(t),weight,host['min'],host['max'],repeat=host.get('repeat',False),mode='motion')
    return dict(parameters=values,unbound=unbound,otherTargetsNotApplied=unapplied)

if __name__=='__main__':
    import argparse,json
    from pathlib import Path
    cli=argparse.ArgumentParser(description='Sample motion3 scalar parameters at a clip-local time; supply authorized model ranges explicitly.')
    cli.add_argument('--motion',required=True,type=Path);cli.add_argument('--bindings',required=True,type=Path);cli.add_argument('--seconds',required=True,type=float);cli.add_argument('--weight',type=float,default=1)
    a=cli.parse_args();print(json.dumps(sample_parameters(compile_clip(json.loads(a.motion.read_bytes())),a.seconds,json.loads(a.bindings.read_bytes()),a.weight),ensure_ascii=False,indent=2))
