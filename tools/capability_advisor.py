"""Source-bound animation decisions. Matching examples are not an independent blind benchmark."""
import argparse
from collections import Counter
from datetime import date
import json
import math
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'knowledge/v101'
EXPECTED={f'T{i:02}' for i in (*range(1,10),*range(11,23))}|{f'SK{i:02}' for i in range(1,17)}


def read(name, root=DIR):
    return json.loads((root/('capability-'+name+'.json')).read_text('utf8'))


def metadata(root=DIR):
    registry,edges,checks,proofs=[read(n,root) for n in ('registry','dependency','regression','evidence')]
    ids=[r['id'] for r in registry]
    if len(ids)!=len(EXPECTED) or set(ids)!=EXPECTED or any(set(d)!=EXPECTED for d in (edges,checks,proofs)):
        raise ValueError('expected the same 37 capability IDs in all manifests')
    done=set()
    def visit(id,active):
        if id in active:raise ValueError('dependency cycle at '+id)
        if id not in EXPECTED:raise ValueError('unknown dependency '+id)
        if id in done:return
        for dep in edges[id]:visit(dep,active|{id})
        done.add(id)
    for r in registry:
        visit(r['id'],set())
        if (set(r['cards'])!={'algorithm','failure','verification'} or
                not all(c.get('body') for c in r['cards'].values()) or not r['fallback'] or not r['sources']):
            raise ValueError('missing study card '+r['id'])
    return registry,edges,checks,proofs


def terms(s):
    out=[]
    for word in re.findall(r'[a-zA-Z0-9_]+|[\u3400-\u9fff]+',s.lower()):
        if re.match(r'[a-z0-9_]',word):out.append(word)
        else:out.extend(word[i:i+2] for i in range(len(word)-1) if len(word)>1)
    return Counter(out)


def vectors(counts,idf):
    v={k:(1+math.log(n))*idf[k] for k,n in counts.items() if k in idf}
    norm=math.sqrt(sum(x*x for x in v.values()))
    return {k:x/norm for k,x in v.items()} if norm else {}


def ndcg(relevance,ideal,k=3):
    """Linear gains. An item with no relevant gold is excluded, never scored as correct."""
    if k<1 or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in [*relevance,*ideal]):
        raise ValueError('nonnegative finite judgments required')
    dcg=lambda a:sum(g/math.log2(i+2) for i,g in enumerate(a[:k]))
    best=dcg(sorted(ideal,reverse=True))
    return dcg(relevance)/best if best else None


def recommend(query,*,scope='host',rights='inspect-only',budget_ms=None,max_age_days=None,today=None,limit=3,root=DIR):
    if (scope not in ('host','physical','independent') or rights not in ('inspect-only','redistribute')
            or not 1<=limit<=10 or budget_ms is not None and (not math.isfinite(budget_ms) or budget_ms<0)
            or max_age_days is not None and max_age_days<0):raise ValueError('invalid decision constraint')
    now=today or date.today()
    reg,edges,checks,proofs=metadata(root)
    counts=[terms(' '.join([r['id'],r['title'],*r['terms']]*2+[r['cards']['failure']['body']])) for r in reg]
    freq=Counter(k for c in counts for k in c)
    idf={k:1+math.log((len(reg)+1)/(n+1)) for k,n in freq.items()}
    q=vectors(terms(query),idf);excluded=Counter();result=[]
    for row,count in zip(reg,counts):
        id=row['id'];proof=proofs[id];reason=None
        if scope in ('physical','independent') and not proof[scope]:reason='NO_'+scope.upper()+'_EVIDENCE'
        elif rights!=proof['sourceRights']:reason='NO_REDISTRIBUTION_PERMISSION'
        elif max_age_days is not None and not 0<=(now-date.fromisoformat(proof['date'])).days<=max_age_days:reason='STALE_OR_FUTURE_EVIDENCE'
        elif budget_ms is not None and (proof['runtimeP95Ms'] is None or proof['runtimeP95Ms']>budget_ms):reason='BUDGET_NOT_ESTABLISHED'
        if reason:
            excluded[reason]+=1;continue
        dv=vectors(count,idf);score=sum(val*dv.get(k,0) for k,val in q.items())
        if re.search(r'(?<![A-Za-z0-9])'+id+r'(?![A-Za-z0-9])',query,re.I):score+=1
        if score<=0:continue
        result.append((score,id,{'unit':id,'title':row['title'],'match':round(score,5),'hypothesis':row['cards']['failure']['body'],
                'algorithm':row['cards']['algorithm']['body'],'discriminatingTest':checks[id]['check'],'projectCommand':checks[id]['command'],
                'scope':proof['scope'],'record':proof['record'],'sourceIds':row['sources'],'dependencies':edges[id],
                'fallback':row['fallback'],'signed':proof['fullAcceptance']}))
    result.sort(key=lambda t:(-t[0],t[1]))
    return {'status':'HYPOTHESES_TO_TEST' if result else 'UNVERIFIED','constraintExclusions':dict(excluded),
            'results':[e[2] for e in result[:limit]],'warning':'Ranking is not a probability, timing measurement, or license grant.'}


def register(commands):
    p=commands.add_parser('capability',help='诊断 v1.0.1 的 37 项能力；未验证约束不会降级为通过')
    p.add_argument('query');p.add_argument('--scope',choices=('host','physical','independent'),default='host')
    p.add_argument('--rights',choices=('inspect-only','redistribute'),default='inspect-only')
    p.add_argument('--budget-ms',type=float);p.add_argument('--max-age-days',type=int)
    p.add_argument('--limit',default=3,type=int)


def run(a):
    print(json.dumps(recommend(a.query,scope=a.scope,rights=a.rights,budget_ms=a.budget_ms,max_age_days=a.max_age_days,limit=a.limit),ensure_ascii=False,indent=2))
    return 0
