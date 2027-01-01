"""Choose the safest reconstruction using observed proxy gaps only, never hidden reference."""
import numpy as np
from tools import learned_infill as ai

def select(values,keep,model,library):
    values=np.asarray(values,float); keep=np.asarray(keep,bool)
    if values.shape!=keep.shape+(4,) or np.any(~np.isfinite(values[keep])):raise ValueError('rotation observations required')
    if not np.array_equal(keep,np.broadcast_to(keep[:,0:1],keep.shape)):raise ValueError('only whole-frame limb masks supported')
    pred={'spline':ai.spline,'nearest':lambda v,k:ai.nearest(v,k,library),'conditional':model.predict}
    safe=values.copy();safe[~keep]=np.nan
    ids=np.flatnonzero(keep[:,0])
    probes=[int(i) for i in ids if i>0 and i+1<len(keep) and keep[i-1,0] and keep[i+1,0]]
    if not probes: return 'spline',ai.spline(safe,keep),{},[]
    scores={name:[] for name in pred}
    for i in probes:
        mask=keep.copy(); mask[i]=False;inputs=safe.copy();inputs[i]=np.nan
        for name,method in pred.items():
            result=method(inputs,mask)
            scores[name].extend(ai.angles(result[i],safe[i]).tolist())
    scores={k:float(np.mean(v)) for k,v in scores.items()}
    choice=min(scores,key=scores.get)
    return choice,pred[choice](safe,keep),scores,probes
