"""Optional cross-height confirmation for split hoof surfaces; never generate a hidden contact.
Only applies after the old proposal declined and all reference heights on both sides contain exactly four persistent rings.
"""
import numpy as np
from tools.quad_landmarks import slices
from tools.quad_sections import stable_supports,predict as sections

def supports(tri):
    base=stable_supports(tri)
    if base['decision']=='CANDIDATE':return base
    tri=np.asarray(tri,float);lo=tri.min((0,1));height=np.ptp(tri[:,:,1])
    levels=(.025,.048,.072,.095);bands=[slices(tri,lo[1]+k*height) for k in levels]
    if sum(len(b)==4 for b in bands)!=3:return base
    bad=next(i for i,b in enumerate(bands) if len(b)!=4);complex_band=bands[bad];h=levels[bad]
    if len(complex_band)<=4:return base
    # Independent slices both below and above the glitch, unlike merely dropping debris from the suspect section.
    def bracket(sign):
        for step in (.006,.012,.018,.024,.030):
            band=slices(tri,lo[1]+(h+sign*step)*height)
            if len(band)==4:return band
        return []
    before,after=bracket(-1),bracket(1)
    if len(before)!=4 or len(after)!=4:return base
    def order(b):
        z=sorted(b,key=lambda v:v[0][1]);return sorted(z[:2],key=lambda v:v[0][0])+sorted(z[2:],key=lambda v:v[0][0])
    around=[order(l) for l in (before,after)]
    means=np.mean([[q for q,a in x] for x in around],axis=0);seps=np.linalg.norm(means[:,None]-means[None,:],axis=2);np.fill_diagonal(seps,np.inf)
    nearest=seps.min(axis=1)
    if min(nearest)<.06*height or min(means[2:,1])-max(means[:2,1])<.18*height:return base
    strong=[];rings=[[] for _ in range(4)]
    for c,area in complex_band:
        ds=np.linalg.norm(means-c,axis=1);i=int(np.argmin(ds))
        if ds[i]>.32*nearest[i] or ds[i]>.09*height:return base
        rings[i].append((c,area))
    if any(not rr for rr in rings):return base
    for i,rr in enumerate(rings):
        rr.sort(key=lambda x:-x[1]);c,a=rr[0];extra=sum(b for _,b in rr[1:]);refArea=np.mean([x[i][1] for x in around])
        if extra>.18*a or not .42<a/refArea<2.4:return base
        strong.append((c,a))
    rows=[order(b) if j!=bad else strong for j,b in enumerate(bands)]+around
    centers=np.array([[c for c,_ in b] for b in rows]);area=np.array([[a for _,a in b] for b in rows]);mid=np.median(centers,axis=0)
    if np.any(area.min(1)<.08*area.max(1)) or np.any(np.linalg.norm(centers-mid,axis=2)>.07*height):return base
    return dict(decision='CANDIDATE',reason='four separate persistent footprints bracket one compound, small-area hoof band',compoundHeight=h,sliceCounts=[len(b) for b in bands],landmarks={k:[p[0],lo[1]+.055*height,p[1]] for k,p in zip(('hindMinus','hindPlus','foreMinus','forePlus'),mid)})

def predict(tri):return sections(tri,support_detector=supports)
