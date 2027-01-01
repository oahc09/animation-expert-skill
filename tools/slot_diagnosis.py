"""Evidence-based single-transition diagnosis; a symptom alone cannot pick a cause."""
import json
import math

def row(data):
    if not isinstance(data,dict):raise ValueError('slot observation must be an object')
    needed={'timeUs','slot','attachment','owner','topology','pointCount','deformOwner','deformCount',
            'world','poseEpoch','cacheEpoch','textureGeneration','assetGeneration'}
    if set(data)!=needed:raise ValueError('slot observation keys differ: '+str(sorted(set(data)^needed)))
    for k in ('slot','attachment','owner','topology'):
        if not isinstance(data[k],str) or not data[k]:raise ValueError(k+' must be a stable id')
    if data['deformOwner'] is not None and not isinstance(data['deformOwner'],str):raise ValueError('deformOwner')
    for k in ('pointCount','deformCount','poseEpoch','cacheEpoch','textureGeneration','assetGeneration'):
        if type(data[k])!=int or data[k]<0:raise ValueError('invalid '+k)
    s=data['timeUs']
    if not isinstance(s,str) or not s.isascii() or not s.strip('-').isdigit() or str(int(s))!=s or not -(1<<63)<=int(s)<1<<63:
        raise ValueError('timeUs needs canonical signed int64 decimal')
    if len(data['world'])!=6 or any(type(v) not in (int,float) or not math.isfinite(v) for v in data['world']):
        raise ValueError('world needs six finite scalars')
    return data

def diagnose(doc):
    samples=doc['samples']
    if not isinstance(samples,list) or len(samples)<2:raise ValueError('at least two samples required')
    for s in samples:row(s)
    if any(int(a['timeUs'])>=int(b['timeUs']) or a['slot']!=b['slot'] for a,b in zip(samples,samples[1:])):
        raise ValueError('one slot, increasing times')
    ablations=doc.get('ablations',{})
    if not isinstance(ablations,dict) or any(k not in ('noFFD','noCache','fixedWorld','reloadTexture') or type(v)!=bool for k,v in ablations.items()):
        raise ValueError('unknown ablation, expected named boolean outcomes')
    for a,b in zip(samples,samples[1:]):
        causes=[]
        def add(id,fields,trial,action):
            outcome=ablations.get(trial)
            causes.append(dict(layer=id,fields={k:b[k] for k in fields},experiment=trial,
                               evidence='confirmed-by-replay' if outcome else 'contradicted-by-replay' if outcome is False else 'unverified',
                               next=action))
        if b['deformCount'] and (b['deformOwner']!=b['owner'] or b['deformCount']!=b['pointCount']):
            add('SK03/06',['owner','deformOwner','topology','pointCount','deformCount'],'noFFD','hold time constant; suppress FFD only, then swap a linked-owner control')
        if b['world']!=a['world'] and b['attachment']!=a['attachment']:
            add('SK02/08/12',['attachment','world'],'fixedWorld','freeze world transform only; movement may be intentional')
        if b['cacheEpoch']!=b['poseEpoch']:
            add('SK14',['poseEpoch','cacheEpoch'],'noCache','disable final geometry cache at the same time')
        if b['textureGeneration']!=b['assetGeneration']:
            add('SK16',['assetGeneration','textureGeneration'],'reloadTexture','reload the current-generation texture only')
        if causes:
            confirmed=[c for c in causes if c['evidence']=='confirmed-by-replay']
            return dict(firstUs=b['timeUs'],slot=b['slot'],candidates=causes,
                        conclusion=confirmed[0]['layer'] if len(confirmed)==1 else 'insufficient-or-competing-evidence',
                        limitations='named interventions supplied by caller, not independently authenticated')
    return dict(firstUs=None,candidates=[],conclusion='no listed invariant violation; inspect next stage')

def run(args):
    if args.trace.resolve()==args.out.resolve():raise ValueError('output would overwrite trace')
    result=diagnose(json.loads(args.trace.read_bytes()))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    return 0
