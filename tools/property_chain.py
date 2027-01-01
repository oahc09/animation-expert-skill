"""Explain the source-shaped *outgoing* scalar ownership of an ordered 4.2 mixing chain.

This is not a full vendor AnimationState player. IDs must describe a single continuous scalar.
Discrete attachments, draw order, and actual event emission use distinct source rules.
"""
from math import isfinite
def nonnegative(v,key):
    if type(v) not in (float,int) or not isfinite(v) or v<0:raise ValueError(key+' must be finite and nonnegative')
    return v
def ratio(entry):return min(1,entry['age']/entry['duration']) if entry['duration'] else 1.
def outgoing(entries):
    if not isinstance(entries,list) or not entries or len(entries)>64:raise ValueError('expected 1..64 ordered entries')
    for e in entries:
        if not isinstance(e.get('keys'),(tuple,list)) or any(not isinstance(k,str) or not k for k in e['keys']) or len(set(e['keys']))!=len(e['keys']):raise ValueError('unique scalar property IDs required')
        for k in ('age','duration','alpha','interrupt','eventThreshold'):
            v=nonnegative(e[k],k)
            if k in ('alpha','interrupt','eventThreshold') and v>1:raise ValueError(k+' exceeds unit interval')
    used=set();trace=[];gates=[]
    for i,e in enumerate(entries[:-1]):
        dest=entries[i+1];progress=ratio(dest);hold=e['alpha']*dest['interrupt']
        gates.append({'from':e['name'],'to':dest['name'],'eventsEligible':not e.get('reverse',False) and progress<e['eventThreshold'],'mix':progress})
        for p in e['keys']:
            first=p not in used;used.add(p);fade=1-progress;next_release=None
            if dest.get('holdPrevious',False):mode='hold-first' if first else 'hold-subsequent';fade=1
            elif not first:mode='subsequent'
            elif p not in dest['keys']:mode='first'
            else:
                unkeyed=next((j for j in range(i+2,len(entries)) if p not in entries[j]['keys']),None)
                if unkeyed is not None and e['duration']>0:
                    mode='hold-mix';next_release=entries[unkeyed]['name'];fade=1-ratio(entries[unkeyed])
                else:mode='hold-first';fade=1
            trace.append({'from':e['name'],'to':dest['name'],'property':p,'mode':mode,'alpha':hold*fade,'releaseBy':next_release})
    return {'outgoing':trace,'eventEligibility':gates}
