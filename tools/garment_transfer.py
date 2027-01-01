"""Bind an open accessory layer to a declared donor surface, never hop across a nearby semantic layer.
Input schema is deliberately explicit: no geometric guess of clothing ownership or skin palette.
"""
import argparse,json
from pathlib import Path
import numpy as np

def project(q,t):
    # Triangle interior projection and all three finite edges; handles obtuse triangles.
    p=t[:,0];u=t[:,1]-p;v=t[:,2]-p;d=q-p
    dot=lambda a,b:np.einsum('ij,ij->i',a,b)
    uu,uv,vv,du,dv=dot(u,u),dot(u,v),dot(v,v),dot(d,u),dot(d,v)
    det=uu*vv-uv*uv;safe=np.abs(det)>np.finfo(float).eps*64*np.maximum(uu*vv,1e-30)
    a=np.divide(du*vv-dv*uv,det,out=np.zeros_like(det),where=safe);b=np.divide(dv*uu-du*uv,det,out=np.zeros_like(det),where=safe)
    bary=np.stack((1-a-b,a,b),axis=1);dist=np.linalg.norm(np.einsum('fj,fjk->fk',bary,t)-q,axis=1);dist[~(safe&(bary>=0).all(1))]=np.inf
    for j in range(3):
        k=(j+1)%3;e=t[:,k]-t[:,j];l=dot(e,e)
        s=np.divide(dot(q-t[:,j],e),l,out=np.zeros_like(l),where=l>0).clip(0,1)
        dd=np.linalg.norm(t[:,j]+s[:,None]*e-q,axis=1);replace=(dd<dist)&safe
        bary[replace]=0;bary[replace,j]=1-s[replace];bary[replace,k]=s[replace];dist[replace]=dd[replace]
    return dist,bary

def transfer(points,vertices,faces,weights,labels,allowed,max_gap,*,tie_fraction=1e-7):
    p=np.asarray(points,float);v=np.asarray(vertices,float);f=np.asarray(faces);w=np.asarray(weights,float);tags=np.asarray(labels)
    if p.ndim!=2 or p.shape[1]!=3 or v.ndim!=2 or v.shape[1]!=3 or f.ndim!=2 or f.shape[1]!=3 or not len(f) or not np.issubdtype(f.dtype,np.integer) or f.min()<0 or f.max()>=len(v) or w.ndim!=2 or len(w)!=len(v) or w.shape[1]<1 or len(tags)!=len(f) or len(allowed)!=len(p):raise ValueError('invalid donor/target shape')
    if not (np.isfinite(p).all() and np.isfinite(v).all() and np.isfinite(w).all() and np.isfinite(max_gap) and max_gap>0 and np.isfinite(tie_fraction) and tie_fraction>=0) or (w<0).any() or not np.allclose(w.sum(1),1,rtol=0,atol=1e-6):raise ValueError('finite normalized weights and positive maximum gap required')
    if any(not isinstance(k,(tuple,list)) or not k or not all(isinstance(x,str) for x in k) for k in allowed):raise ValueError('explicit list of permitted surface labels required for each target')
    tri=v[f];eps=max(1e-12,float(np.linalg.norm(np.ptp(v,axis=0)))*tie_fraction);out=[];cache={}
    for point,group in zip(p,allowed):
        key=tuple(sorted(set(group)))
        if key not in cache:cache[key]=np.flatnonzero(np.isin(tags,key))
        ok=cache[key]
        if not len(ok):out.append({'status':'NO_DONOR'});continue
        dd,b=project(point,tri[ok]);best=int(np.argmin(dd));d=float(dd[best])
        if not np.isfinite(d) or d>max_gap:out.append({'status':'OUTSIDE_REACH'});continue
        ties=np.flatnonzero(np.abs(dd-d)<=eps);vals=np.einsum('nj,njk->nk',b[ties],w[f[ok[ties]]])
        if len(vals)>1 and np.any(np.max(vals,axis=0)-np.min(vals,axis=0)>1e-5):
            out.append({'status':'AMBIGUOUS_BIND','donorFaces':ok[ties].tolist()});continue
        idx=ok[best];ww=np.maximum(0.,b[best]@w[f[idx]]);ww/=ww.sum()
        out.append({'status':'BOUND','triangle':int(idx),'distance':d,'barycentric':b[best].tolist(),'weights':ww.tolist()})
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('input',type=Path);ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();d=json.loads(args.input.read_bytes());x=transfer(d['points'],d['vertices'],d['triangles'],d['weights'],d['donorGroups'],d['allowedDonors'],d['maxGap']);args.out.write_text(json.dumps(x,indent=2)+'\n')
    if any(row['status']!='BOUND' for row in x):raise SystemExit(3)
