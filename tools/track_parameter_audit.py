"""Estimate/validate a constant-velocity alternative strictly before evaluating its contiguous future segment.
Unknown/occluded guide positions remain absent; this API neither fills nor exports animation keys.
Pixel coordinates must already have the measured camera motion removed. Durations are source microseconds.
"""
import argparse,json
from pathlib import Path
import numpy as np

def checked(rows):
    if not isinstance(rows,list) or not rows:raise ValueError('nonempty sequence required')
    ts=[];xy=[]
    for row in rows:
        t=row['atUs'];p=row['xy']
        if type(t)!=int or (ts and ts[-1]>=t):raise ValueError('strictly increasing integer timestamps required')
        ts.append(t)
        if p is None:xy.append(None);continue
        q=np.asarray(p,float)
        if q.shape!=(2,) or not np.isfinite(q).all():raise ValueError('expected two finite observed coordinates')
        xy.append(q)
    return ts,xy

def solve(t,y):
    # Repeated median pair slope is not assumed: this is the Theil--Sen componentwise median.
    i,j=np.triu_indices(len(t),1);sl=np.median((y[j]-y[i])/(t[j,None]-t[i,None]),axis=0)
    return np.median(y-t[:,None]*sl,axis=0),sl

def estimate(train,validation,block=3):
    t,y=checked(train);v,z=checked(validation)
    if t[-1]>=v[0]:raise ValueError('training and selection must not overlap')
    if min(len(t),len(v))<3 or block<2:raise ValueError('insufficient contiguous evidence')
    if any(q is None for q in y+z):return {'decision':'UNKNOWN','reason':'unknown observed point inside training/selection interval'}
    # Each deleted contiguous block leaves a separately fitted parameter; sensitivity, not a calibrated confidence interval.
    if len(t)<max(6,2*block):return {'decision':'UNKNOWN','reason':'insufficient independent time blocks'}
    x=(np.array(t,dtype=np.int64)-t[0])/1e6;u=(np.array(v,dtype=np.int64)-t[0])/1e6;Y=np.asarray(y);Z=np.asarray(z);a,b=solve(x,Y)
    rmse=lambda e:float(np.sqrt(np.mean(np.sum(e*e,axis=1))))
    baseline=Y[-1];linear=rmse(a+b*u[:,None]-Z);still=rmse(baseline-Z);bands=[]
    for i in range(0,len(t),block):
        mask=np.ones(len(t),bool);mask[i:i+block]=False
        if sum(mask)>=3:bands.append(solve(x[mask],Y[mask])[1])
    choose=linear<still
    return {'decision':'FORECAST','model':'constant-velocity' if choose else 'hold-last-observation','originUs':t[0],'lastSelectionUs':v[-1],'trainCount':len(t),'selectionCount':len(v),'intercept':(a if choose else baseline).tolist(),'velocityPxPerSec':(b if choose else np.zeros(2)).tolist(),'candidateVelocity':b.tolist(),'deletedBlockVelocityEnvelope':[np.min(bands,axis=0).tolist(),np.max(bands,axis=0).tolist()],'deletedBlockCount':len(bands),'selectedRMSEPx':min(linear,still),'linearSelectionRMSEPx':linear,'stillSelectionRMSEPx':still}
def audit(frozen,test):
    t,y=checked(test)
    if frozen['decision']!='FORECAST':return {'decision':'UNSCORED','reason':frozen['reason']}
    if frozen['lastSelectionUs']>=t[0]:raise ValueError('audit must be later than all selection observations')
    if any(q is None for q in y):return {'decision':'UNSCORED','reason':'gap in the requested continuous future observations','timestamps':t}
    u=(np.array(t,dtype=np.int64)-frozen['originUs'])/1e6
    e=np.asarray(frozen['intercept'])+u[:,None]*np.asarray(frozen['velocityPxPerSec'])-np.array(y)
    return {'decision':'SCORED','fromUs':t[0],'toUs':t[-1],'count':len(t),'rmsePx':float(np.sqrt(np.mean(np.sum(e*e,axis=1)))),'maxPx':float(np.linalg.norm(e,axis=1).max())}
if __name__=='__main__':
    p=argparse.ArgumentParser();subs=p.add_subparsers(dest='op',required=True)
    for name,keys in [('freeze',('train','validation')),('score',('frozen','test'))]:
        k=subs.add_parser(name)
        for a in keys:k.add_argument(a,type=Path)
        k.add_argument('--out',type=Path,required=True)
    arg=p.parse_args();load=lambda x:json.loads(x.read_bytes());v=estimate(load(arg.train),load(arg.validation)) if arg.op=='freeze' else audit(load(arg.frozen),load(arg.test))
    with arg.out.open('x') as f:json.dump(v,f,indent=2,allow_nan=False);f.write('\n')
