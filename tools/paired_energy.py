"""Offline numerical audit of equal-work device energy/latency traces, not a collector or a release signature.
See docs/physical-evidence-entry-2027-01-01.md. Never infer display presentation from a UI callback.
"""
import argparse,csv,hashlib,json,math
from pathlib import Path
from bisect import bisect_right

def check(ok,msg):
    if not ok:raise ValueError(msg)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def finite(x,name):
    if type(x)==bool:raise ValueError(name)
    v=float(x);check(math.isfinite(v),name);return v
def rows(root,ref,columns):
    p=(root/ref['path']).resolve();check(p.is_relative_to(root.resolve()) and p.is_file() and digest(p)==ref['sha256'],'missing or changed raw '+str(ref['path']))
    with p.open(newline='',encoding='utf8') as f:
        r=csv.DictReader(f);check(r.fieldnames==columns,'wrong column names/units');return list(r)
def pct95(x):
    check(len(x)>0,'empty distribution');return sorted(x)[max(0,math.ceil(.95*len(x))-1)]
def calculate(root,spec,mode):
    r=spec[mode];power=rows(root,r['power'],['elapsedNs','milliwatts']);ev=rows(root,r['events'],['id','action','inputNs','presentNs','periodNs'])
    check(r.get('presentationSource') in ('EGL_ANDROID_get_frame_timestamps','SurfaceFlinger FrameTimeline','external high-speed camera calibrated to input clock'),'actual presentation required, not render callback')
    pairs=[(int(x['elapsedNs']),finite(x['milliwatts'],'nonfinite power')) for x in power]
    gap=finite(spec['maxPowerGapMs'],'max gap')*1e6
    check(len(pairs)>=2 and all(t>=0 and p>=0 for t,p in pairs) and all(0<b[0]-a[0]<=gap for a,b in zip(pairs,pairs[1:])),'power gap, non-monotonic clock, negative draw or empty data')
    t=[x[0] for x in pairs];w=[x[1] for x in pairs]
    def sample(x):
        i=max(0,min(len(t)-2,bisect_right(t,x)-1));return w[i]+(w[i+1]-w[i])*((x-t[i])/(t[i+1]-t[i]))
    windows={};end=None;origin=r['startNs'];check(type(origin)==int and origin>=0,'bad monotonic origin')
    for x in spec['phases']:
        key=x['name'];a,b=x['fromMs'],x['toMs'];check(key and key not in windows and type(a)==int and type(b)==int and a>=0 and b>a and (end==a or (end is None and a==0)),'overlapping or missing phases')
        start=origin+a*1000000;last=origin+b*1000000;check(t[0]<=start<last<=t[-1],'instrument must cover both phase boundaries')
        ts=[start]+[v for v in t if start<v<last]+[last];ws=[sample(x) for x in ts];j=math.fsum((q-p)*(m+n)*.5e-12 for p,q,m,n in zip(ts,ts[1:],ws,ws[1:]))
        windows[key]={'joules':j,'seconds':(b-a)*.001,'sampleIntervals':len(ts)-1,'meanWatts':j/((b-a)*.001)};end=b
    check(end is not None and end>=1800000 and 'idle' in windows and 'interactive' in windows,'missing 30 min active and idle interval')
    a=next(x for x in spec['phases'] if x['name']=='interactive');events={};prior=-1
    for e in ev:
        key=e['id'];i=int(e['inputNs']);p=int(e['presentNs']);period=int(e['periodNs']);at=i-origin
        check(key and key not in events and e['action'].strip() and i>=prior and a['fromMs']*1e6<=at<a['toMs']*1e6 and p>=i and p<=origin+end*1000000 and 0<period<=1000000000,'invalid, duplicated or out-of-window input/presentation')
        events[key]={'action':e['action'],'relativeInputNs':at,'latencyMs':(p-i)/1e6,'periodNs':period};prior=i
    check(len(events)>0,'no completed interactive actions');return windows,events

def audit(path):
    spec=json.loads(path.read_bytes());check(spec.get('schema')=='animation-energy-pair/1','unknown energy protocol')
    cond=spec['baseline']['condition'];other=spec['adaptive']['condition']
    required=('deviceStudyId','build','fixture','viewport','brightness','network','instrument','calibration','clockAlignment','inputScript','supply')
    check(cond==other and all(isinstance(cond.get(k),str) and cond[k].strip() for k in required),'mismatched or incomplete experimental conditions')
    check(type(spec['synthetic'])==bool,'declare synthetic status');u=finite(spec['absoluteMeterUncertaintyMw'],'invalid uncertainty');check(u>0,'meter uncertainty must be supplied')
    tol=finite(spec['inputAlignmentToleranceMs'],'invalid event tolerance');check(tol>=0,'negative event tolerance')
    fixed,events=calculate(path.parent,spec,'baseline');var,paired=calculate(path.parent,spec,'adaptive')
    check(list(events)==list(paired),'completed event identities/order changed')
    commanded=rows(path.parent,spec['commands'],['id','action','relativeInputNs'])
    check([x['id'] for x in commanded]==list(events),'completed events differ from frozen command ledger')
    for x in commanded:
        for result in (events,paired):
            e=result[x['id']];check(x['action']==e['action'] and abs(int(x['relativeInputNs'])-e['relativeInputNs'])<=tol*1e6,'presentation does not match frozen command ledger')
    for k in events:
        check(events[k]['action']==paired[k]['action'] and abs(events[k]['relativeInputNs']-paired[k]['relativeInputNs'])<=tol*1e6,'scripted input or timing changed')
    idle=fixed['idle']['joules']-var['idle']['joules'];bound=2*u*fixed['idle']['seconds']*.001
    # Report per observed adaptive refresh period; aggregating a few 120 Hz actions with many 60 Hz ones can hide regressions.
    buckets={}
    for p in sorted(set(a['periodNs'] for a in paired.values())):
        keys=[k for k,e in paired.items() if e['periodNs']==p];before=pct95([events[k]['latencyMs'] for k in keys]);after=pct95([paired[k]['latencyMs'] for k in keys])
        buckets[str(p)]={'events':len(keys),'fixedP95Ms':before,'adaptiveP95Ms':after,'deltaMs':after-before,'withinOnePeriod':after-before<=p/1e6}
    total=lambda w:sum(v['joules'] for v in w.values())
    return {'schema':spec['schema'],'synthetic':spec['synthetic'],'status':'ANALYSIS_ONLY_NOT_SIGNED','protocolSHA256':digest(path),'baseline':fixed,'adaptive':var,'completedActions':len(events),'interactiveJoulesPerAction':[fixed['interactive']['joules']/len(events),var['interactive']['joules']/len(events)],'totalJoules':[total(fixed),total(var)],'idleSavingJoules':idle,'combinedWorstCaseInstrumentBoundJoules':bound,'savingExceedsMeterBound':idle>bound,'latencyByAdaptivePeriodNs':buckets,'limits':'Linear power interpolation; worst-case absolute meter bias only. Thermal drift, placement, clock calibration, presentation provenance and raw-device authenticity require independent inspection.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('protocol',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=audit(a.protocol)
    with a.out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False);f.write('\n')
