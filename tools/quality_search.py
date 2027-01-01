"""Reproducible error attribution and gated parameter fitting. RGB motion-compensation uses only an explicitly trusted warp."""
import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr

def compensated(cur,ref,flow_x,cur_ids,prev_ids):
    if len(cur)!=len(ref) or len(cur)!=len(flow_x) or len(cur_ids)!=len(cur) or len(prev_ids)!=len(cur):raise ValueError('unaligned inputs')
    out=[]
    for i in range(1,len(cur)):
        dx=int(flow_x[i]);old=np.roll(prev_ids[i],dx,axis=1);good=(old==cur_ids[i])&(old>=0)
        if dx>0:good[:,:dx]=False
        if dx<0:good[:,dx:]=False
        delta=(cur[i]-np.roll(cur[i-1],dx,axis=1))-(ref[i]-np.roll(ref[i-1],dx,axis=1))
        out.append(dict(frame=i,qualified=int(good.sum()),unknown=int(good.size-good.sum()),mean=None if not good.any() else float(np.abs(delta[good]).mean())))
    return out

def assess(prior,candidate,target,baseline,locked,contact,events,baseline_events,hold):
    prior,candidate,target,baseline=np.asarray(prior),np.asarray(candidate),np.asarray(target),np.asarray(baseline)
    for v in (prior,candidate,target,baseline):
        if v.ndim!=1 or v.shape!=prior.shape or not np.isfinite(v).all():raise ValueError('finite aligned one-dimensional tracks required')
    for mask in (locked,contact,hold):
        if np.asarray(mask).dtype!=bool or np.asarray(mask).shape!=prior.shape:raise ValueError('explicit aligned boolean masks required')
    if not np.any(hold):raise ValueError('empty holdout')
    held=lambda x:float(np.sqrt(np.mean((x[hold]-target[hold])**2)))
    old,new=held(prior),held(candidate)
    errors=[]
    if new>=old-1e-8:errors.append('holdout-not-improved')
    if np.any(abs(candidate[locked]-baseline[locked])>1e-9):errors.append('locked-key')
    if np.any(abs(candidate[contact]-baseline[contact])>1e-9):errors.append('contact')
    if tuple(events)!=tuple(baseline_events):errors.append('event-times')
    return dict(old=old,new=new,reasons=errors,accepted=not errors)

def tune(track,reference,train,hold,locked,contact,events,budget=24):
    if budget<5 or budget>256 or len(track)<10 or not np.any(train) or not np.any(hold) or np.any(train&hold) or not np.all(hold[np.flatnonzero(hold)[0]:]):raise ValueError('requires nonempty contiguous future holdout')
    u=np.linspace(0,1,len(track));B=np.column_stack([np.sin(2*np.pi*u),np.sin(5*np.pi*u+.3)])
    B[locked|contact]=0;fit=np.asarray(train)&~(locked|contact)
    if fit.sum()<4:raise ValueError('insufficient unlocked training samples')
    proj=lambda q:np.asarray(track)+B@np.asarray(q)
    scale=.02
    def loss(q):
        r=(proj(q)[fit]-reference[fit])/scale;return float(np.mean(2*scale**2*(np.sqrt(1+r*r)-1)))
    least=least_squares(lambda q:(proj(q)-reference)[fit],[0.,0.],bounds=([-1.,-1.],[1.,1.]),loss='soft_l1',f_scale=scale,max_nfev=budget)
    # Deterministic two-parameter GP expected-improvement alternative; never evaluate the future holdout while searching.
    grid=np.stack(np.meshgrid(np.linspace(-1,1,21),np.linspace(-1,1,21)),axis=-1).reshape(-1,2)
    X=[np.array(q) for q in [(0,0),(-.6,-.6),(.6,.6),(-.6,.6),(.6,-.6)]]
    Y=[loss(q) for q in X];kernel=lambda a,b:np.exp(-np.sum((a[:,None]-b[None,:])**2,axis=2)/(.45**2*2))
    while len(X)<budget:
        xx,yy=np.array(X),np.array(Y);K=kernel(xx,xx)+np.eye(len(xx))*1e-7;k=kernel(grid,xx)
        yy=(yy-yy.mean())/max(1e-9,yy.std());mu=k@np.linalg.solve(K,yy)
        sd=np.sqrt(np.maximum(1e-10,1-np.sum(k*np.linalg.solve(K,k.T).T,axis=1)));z=(yy.min()-mu)/sd
        ei=(yy.min()-mu)*ndtr(z)+sd*np.exp(-z*z/2)/np.sqrt(2*np.pi)
        ei[np.min(np.linalg.norm(grid[:,None]-xx[None,:],axis=2),axis=1)<1e-8]=-np.inf
        q=grid[np.argmax(ei)];X.append(q);Y.append(loss(q))
    result={}
    for name,q,count in [('boundedTRF',least.x,int(least.nfev)),('boundedGP',X[int(np.argmin(Y))],len(Y))]:
        v=proj(q);g=assess(track,v,reference,track,locked,contact,events,events,hold)
        result[name]=dict(q=np.asarray(q).tolist(),gates=g,evaluations=count,selected='candidate' if g['accepted'] else 'original')
    return result,B
