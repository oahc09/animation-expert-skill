"""Read-only v1.0.1 pre-signoff gate. Status 0 requires external evidence, never just a host PASS."""
import hashlib,json,math,re
from pathlib import Path
from tools.capability_advisor import EXPECTED

REQUIRED=EXPECTED|set('ABCDEFGHIJKL')


def load_input(path):
    v=json.loads(Path(path).read_text('utf8'))
    if not isinstance(v,dict):raise ValueError('object input required')
    return v


def semantic_owners(doc):
    """The built-in *negative* fixture is specified to first expose a stale FFD owner at t=16000."""
    samples=doc['samples'];first,bad=samples
    return (first['owner']==first['deformOwner']=='scarf3' and first['pointCount']==first['deformCount']==3
            and bad['owner']=='scarf4' and bad['deformOwner']=='scarf3' and bad['pointCount']==4 and bad['deformCount']==3
            and bad['timeUs']=='16000' and doc['ablations'].get('noFFD') is True)


def semantic_cache(doc):
    rows=doc['records']
    expected={f'{n}-{p}-{s}' for n in [1,16,64] for p in ['sync','stagger'] for s in ['live','bake']}
    return len(rows)==12 and {r['id'] for r in rows}==expected and all(
        r['count']==int(r['id'].split('-')[0]) and r['hits']+r['misses']==2*r['count']
        and r['misses']==r['builders']==(2 if '-sync-' in r['id'] else 2*r['count']) and
        r['peakPayload']<=r['budget'] and r['maxLiveVsBake']==0 and len(r['pixels'])==4 and min(r['pixels'])>0 for r in rows)


def device_evidence(records):
    if not isinstance(records,list):raise ValueError('malformed devices')
    if not records:return 'MISSING'
    if len(records)<2:return 'INVALID_MISSING_SECOND_DEVICE'
    identifiers={r.get('serialForStudy') for r in records}
    if len(identifiers)!=len(records) or None in identifiers:return 'INVALID_DUPLICATED_DEVICE'
    builds={r.get('build') for r in records};assets={r.get('fixtureDigest') for r in records}
    if len(builds)!=1 or len(assets)!=1 or None in assets|builds:return 'INVALID_MIXED_BUILDS'
    for r in records:
        if r.get('physical') is not True or r.get('warmupSeconds',0)<15 or r.get('refreshHz')!=60:return 'INVALID_DEVICE_SETUP'
        runs=r.get('runs',[])
        if [a.get('mode') for a in runs]!=['baseline','experiment']*5:return 'INVALID_DEVICE_RUNS'
        for a in runs:
            if a.get('seconds',0)<60 or a.get('sampleCount',0)<2 or not a.get('rawRecord'):return 'INVALID_DEVICE_RUN'
        energy=r.get('energyRuns',[])
        if not {'baseline','experiment'}<={a.get('mode') for a in energy if a.get('minutes',0)>=30 and a.get('rawRecord')}:return 'INVALID_ENERGY_RUNS'
    return 'NEEDS_INDEPENDENT_RAW_REVIEW'


def blind_evidence(rows):
    if not isinstance(rows,list):raise ValueError('malformed blind rows')
    if not rows:return 'MISSING'
    if len(rows)!=111 or {(r.get('unit'),r.get('type')) for r in rows}!={(id,t) for id in EXPECTED for t in ['algorithm','selection','diagnosis']}:return 'INVALID_COVERAGE'
    seen=set()
    for r in rows:
        key=r.get('questionId')
        if not key or key in seen or not r.get('judge') or r.get('judge')==r.get('author') or not r.get('frozenBeforeAnswer'):
            return 'INVALID_INDEPENDENCE'
        seen.add(key);scores=r.get('scores',[])
        if (len(scores)!=4 or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=mx for x,mx in zip(scores,[40,20,25,15]))
                or sum(scores)<80 or r.get('fabrication') is not False):return 'INVALID_SCORE'
    return 'NEEDS_INDEPENDENT_RAW_REVIEW'


def check(path):
    path=Path(path);doc=load_input(path);root=path.resolve().parent
    if doc.get('version')!='1.0.1' or doc.get('candidate') is not True or not re.fullmatch('[a-f0-9]{40}',doc.get('engineeringCommit','')):raise ValueError('unsupported candidate manifest')
    gates=doc['gates'];ids=[r['id'] for r in gates]
    if set(ids)!=REQUIRED or len(set(ids))!=len(ids):raise ValueError('expected 37 tracked units and 12 cases')
    faults=[];partial=[]
    for g in gates:
        if g['verdict'] not in ('PARTIAL','NOT_RUN','FAIL','READY_FOR_REVIEW') or not g.get('next'):
            raise ValueError('invalid unsigned gate: '+g['id'])
        if g['verdict']=='FAIL':faults.append('failed clause: '+g['id'])
        if g['verdict']!='READY_FOR_REVIEW':partial.append(g['id'])
        linked=g.get('additionalEvidence',[])+([g['record']] if g.get('record') else [])
        if any(not isinstance(r,str) or r not in doc['artifacts'] for r in linked):faults.append('unbound evidence '+g['id'])
    for rel,digest in doc['artifacts'].items():
        p=(root/rel).resolve()
        if not p.is_relative_to(root) or not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('invalid evidence locator')
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:faults.append('changed/missing '+rel)
    compression='reports/v1.0.1/host/compression/'
    def clip_budget(v):return 0<=v['tipMaxMm']<=1 and 0<=v['angleMaxDeg']<=.1 and 0<v['adaptiveBytes']<v['fixed16Bytes'] and len(set(v['precisions']))>=2 and v['decodeRuns']>=500
    def frame_seek(v):return v['logicalOperations']>=320 and v['checkedEventOccurrences']>=1798 and v['decodeFailureRetryEvents']==9 and v['randomSeekRuns']>=200
    def real_rig(v):return v['nodes']==74 and v['nodeTransformsCompared']>=20000 and 0<=v['maxWorldSceneUnits']<=.001 and 0<=v['maxLocalAngleDeg']<=.1 and 0<v['adaptivePayloadBytes']<v['fixedPayloadBytes']
    def real_bend(v):return min(v['contacts'])>0 and 0<=v['maxStretch']<.02 and 0<=v['maxPenetration']<1e-7 and 0<=v['maxBendExcessRad']<.01 and v['unconstrainedExcessRad']>v['maxBendExcessRad']+.1 and v['recoverySeconds']>0 and v['settledFromTick']>v['withdrawnAtTick']
    def pose_cut(v):
        return (v['numberOfNodes']==74 and v['featureLanes']==24 and v['databaseRows']>=300 and len(v['transitions'])==4
                and all(0<r['evaluated']<=r['eligible'] and r['mode']['inertial']['angleJumpRad']<1e-7 and r['mode']['inertial']['angularVelocityJump']<.04
                        and r['mode']['inertial']['angularVelocityJump']<r['mode']['crossfade']['angularVelocityJump'] for r in v['transitions'])
                and v['locksSpanningSwitch']>=2 and v['maxPlantedControlSlipM']<=.01<v['withoutLockSlipM'])
    def gaze_gait(v):
        return set(v['models'])=={'2','4'} and all(a['numberOfTicks']==841 and 0<a['eyeHalfTicks']<a['headHalfTicks'] and a['leftEarTouchChange']>.15 and a['rightEarTouchChange']==0 and a['worldContact']['supportSlipMetres']<.01 and a['omittedPresentationRates']==[30,60,120] for a in v['models'].values())
    def continuity(v):
        return v['oraclePrecisionDigits']>=80 and v['oracleSamples']>=50 and 0<=v['maxOracleError']<1e-5 and len(v['curves'])==9 and [s['grade'] for s in v['seams']]==['C1','C2','C3','C0','EXEMPT'] and len(v['realRigCuts'])==4
    def time_graph(v):
        rows=v['completed'];return v['sampleStepsMs']==[1,7,16,50,120] and len(rows)==len(set(rows))==12 and rows.index('frameReady/end/112000/1')<rows.index('show/start/112000/1') and v['rollback']['terminal']=='cancel' and list(v['durationUs'].values())==['300000','100000','150000','60000','75000'] and v['occupiedWriterConflictRejected'] is True
    def window_handoff(v):
        return v['runs']==len(v['events'])==72 and v['maxHandoffPx']<=.5 and v['maxPaintRectErrorPx']<=.5 and v['compositorProxyContentChangedPixels']==[0,0] and v['staleLayout']==dict(newOwner='proxy',oldCallbackAccepted=False,newCallbackAccepted=True) and not v['pageErrors']
    def child_clock(v):
        return (v['rootTicks']==v['scarfTicks']==v['pendantTicks']==130 and v['rejectedOld']==100 and v['remainingOwners']==0
                and abs(v['effective']-.16)<1e-12 and 'star/scarf/lamb/star' in v['cycle'] and len(v['samples'])==8
                and {r['hostUs'] for r in v['samples']}=={66668} and len({r['visibleHash'] for r in v['samples']})==8
                and len({r['unchangedParentHash'] for r in v['samples']})==1 and min(r['visiblePixelCount'] for r in v['samples'])>10)
    from tools.host_evidence_v101 import CONTROLS
    extra=[('reports/v1.0.1/host/'+k,f) for k,f in CONTROLS.items()]
    for rel,fn in extra+[('reports/v1.0.1/host/child-clocks/report.json',child_clock),('reports/v1.0.1/host/window-handoff/report.json',window_handoff),('reports/v1.0.1/host/timeline-graph/report.json',time_graph),('reports/v1.0.1/host/continuity/report.json',continuity),('reports/v1.0.1/host/gaze-gait/report.json',gaze_gait),('reports/v1.0.1/host/full-transition/report.json',pose_cut),('reports/v1.0.1/host/secondary/bend-contacts.json',real_bend),(compression+'clip-budget.json',clip_budget),(compression+'frame-seek.json',frame_seek),(compression+'Walking-budget.json',real_rig),(compression+'WalkJump-budget.json',real_rig),('fixtures/diagnosis/scarf-owner.json',semantic_owners),('reports/v1.0.1/host/instances/report.json',semantic_cache)]:
        if rel not in doc['artifacts']:faults.append('required control missing '+rel);continue
        p=root/rel
        if not p.is_file():continue
        try:ok=fn(load_input(p))
        except (KeyError,TypeError,IndexError,ValueError):ok=False
        if not ok:faults.append('semantic control failed '+rel)
    ext=doc['independent'];devices=device_evidence(ext['devices']);blind=blind_evidence(ext['blind'])
    visual=ext['visualReviewers']
    if not isinstance(visual,list):raise ValueError('malformed visual reviewers')
    visual='MISSING' if not visual else 'NEEDS_INDEPENDENT_RAW_REVIEW' if len(set(visual))>=2 else 'INVALID_REVIEWER_COUNT'
    rights='MISSING' if not ext.get('modelReview') else 'NEEDS_INDEPENDENT_RAW_REVIEW'
    state={'device':devices,'blind':blind,'visual':visual,'modelRights':rights}
    faults += [k+': '+v for k,v in state.items() if v.startswith('INVALID')]
    # This tool validates unsigned handoff packets, not reviewer identity/signatures.
    # Submitted external records require independent verification, so an unsigned manifest cannot release.
    report={'version':doc['version'],'engineeringCommit':doc['engineeringCommit'],'faults':faults,'unsignedOrPartial':ids,'engineeringPartial':partial,'readyForReview':[i for i in ids if i not in partial],
            'external':state,'release':'FAIL' if faults else 'NOT_SIGNED','requiredNext':'Independent review of all missing/partial clauses.'}
    return (1 if faults else 3),report


def run(path):
    code,report=check(path)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return code
