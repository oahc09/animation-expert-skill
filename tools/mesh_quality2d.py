"""Measure a triangular mesh against its no-deform pose, in the same coordinate space."""
from math import isfinite

def winding(reference,actual,indices,minRatio=.05):
    if not isfinite(minRatio) or not 0<=minRatio<1:raise ValueError('minRatio must be in [0,1)')
    if len(reference)!=len(actual) or len(indices)%3:raise ValueError('inconsistent vertices/faces')
    if any(len(v)!=2 or not all(isfinite(c) for c in v) for v in [*reference,*actual]):raise ValueError('nonfinite 2D vertex')
    rows=[]
    for i in range(0,len(indices),3):
        ids=indices[i:i+3]
        if any(type(k)is not int or not 0<=k<len(reference) for k in ids):raise ValueError('invalid index')
        def signed(vs):
            (a,b),(c,d),(e,f)=(vs[k] for k in ids);return ((c-a)*(f-b)-(d-b)*(e-a))/2
        r=signed(reference);v=signed(actual)
        # The bound is relative to local edge size (not a fixed world area).
        size=max(sum((reference[k][u]-reference[l][u])**2 for u in (0,1)) for k,l in zip(ids,ids[1:]+ids[:1]))
        ratio=v/r if abs(r)>1e-12*size else None
        status='UNDEFINED_REFERENCE' if ratio is None else 'FLIPPED' if ratio<0 else 'NEAR_COLLAPSED' if ratio<=minRatio else 'OK'
        rows.append(dict(face=i//3,referenceArea=r,actualArea=v,areaRatio=ratio,status=status))
    return rows
