"""Sample a restricted, explicit DragonBones open 2D path projection; geometric tangents are ours."""
import bisect
import math
def _xy(v):
    if not isinstance(v,(list,tuple)) or len(v)!=2 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in v):
        raise ValueError('coordinate must be a finite [x,y] pair')
    return tuple(map(float,v))
def _point(p,t):
    s=1-t;w=(s*s*s,3*s*s*t,3*s*t*t,t*t*t);return tuple(sum(a*v[i]for a,v in zip(w,p))for i in range(2))
def _chords(p,n):
    acc=[];prev=p[0];d=0.
    for j in range(1,n+1):
        v=_point(p,j/n);d+=math.dist(prev,v);acc.append(d);prev=v
    return acc
def _find(ends,s):
    i=min(len(ends)-1,bisect.bisect_left(ends,s));prev=0. if i==0 else ends[i-1]
    if ends[i]==prev:return i,0.
    return i,(s-prev)/(ends[i]-prev)
class SourceOpenPath:
    """Fixed source percentage position policy, not a renderer or a proprietary tangent emulation.

    Weighted paths must provide world coordinates already resolved by a caller, never silently
    treat rest controls as skinned world coordinates. Unweighted parent transforms are explicit.
    """
    def __init__(self,display,*,resolved=None,parent=(1,0,0,1,0,0)):
        if any(type(display[k]) is not bool for k in ('closed','constantSpeed') if k in display):raise ValueError('path mode flags must be boolean')
        if display.get('type')!='path' or display.get('closed',False):raise ValueError('only open path displays supported')
        v=display.get('vertices',[])
        if len(v)<12 or len(v)%2 or len(v)>390:raise ValueError('invalid source path size')
        src=[_xy(v[i:i+2]) for i in range(0,len(v),2)]
        if (len(src)-3)%3:raise ValueError('open path expects outer guard points and connected cubic controls')
        if resolved is None:
            if 'weights' in display:raise ValueError('weighted path requires caller-resolved world points')
            if len(parent)!=6 or not all(math.isfinite(x)for x in parent):raise ValueError('invalid parent')
            a,b,c,d,x,y=parent;points=[(a*u+c*w+x,b*u+d*w+y)for u,w in src]
        else:
            if len(resolved)!=len(src):raise ValueError('incomplete resolved points')
            points=[_xy(v)for v in resolved]
        self.curves=[points[i:i+4]for i in range(1,len(points)-3,3)]
        self.fine=[];self.ends=[];total=0.;self.constant=display.get('constantSpeed',False)
        for p in self.curves:
            lengths=_chords(p,10);coarse=_chords(p,4)[-1]
            if not coarse>0 or not math.isfinite(lengths[-1]):raise ValueError('degenerate or non-finite curve')
            total+=coarse;self.ends.append(total);self.fine.append(lengths)
        if not self.constant:
            supplied=display.get('lengths',[])
            if len(supplied)!=len(self.curves) or not all(math.isfinite(x) and x>y for x,y in zip(supplied,[0]+list(supplied[:-1]))):raise ValueError('missing or nonmonotonic authored cumulative lengths')
            self.ends=list(supplied)
    def sample(self,f):
        if not math.isfinite(f) or not 0<=f<=1:raise ValueError('open source percentage must lie in [0,1]')
        i,t=_find(self.ends,f*self.ends[-1])
        if self.constant:
            fine=self.fine[i];j,u=_find(fine,t*fine[-1]);t=(j+u)/len(fine)
        return _point(self.curves[i],t)
