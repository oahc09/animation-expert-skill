"""Offline reviewer-only staging utility. It cannot grade its own implementation or sign a release."""
from __future__ import annotations
import argparse, hashlib, json, os, random, re, secrets, unicodedata, zipfile
from pathlib import Path
from tools.capability_advisor import EXPECTED

TYPES=('algorithm','selection','diagnosis')
DIMENSIONS=('anticipation','rhythm','balance','followThrough','transition')
SCORES={'correctness':40,'source':20,'verification':25,'limits':15}
def serial(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def digest(data):return hashlib.sha256(data).hexdigest()
def norm(text):return ''.join(c for c in unicodedata.normalize('NFKC',text).casefold() if c.isalnum())
def require(ok,message):
    if not ok:raise ValueError(message)
def checkout(revision):
    require(bool(re.fullmatch('[0-9a-f]{40}',revision)),'pin a complete commit')
def private_and_public(public,private):
    public=Path(public).resolve();private=Path(private).resolve()
    require(public.parent!=private.parent and public not in private.parents and private not in public.parents,'use separate solver and restricted reviewer directories')
    require(not public.exists() and not private.exists(),'outputs already exist; never overwrite a freeze')
    return public,private
def write_exclusive(path,b,restricted=False):
    path.parent.mkdir(mode=0o700 if restricted else 0o755,parents=True,exist_ok=True)
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600 if restricted else 0o644),'wb') as f:f.write(b)
def blind(src,public,private,revision,implementers,solver):
    checkout(revision);public,private=private_and_public(public,private)
    require(src.get('holdoutExaminedBy') not in {None,'',solver,*implementers},'independent author must check holdout provenance')
    curator=src['holdoutExaminedBy'];rows=src['questions']
    require(isinstance(rows,list) and len(rows)==111,'exactly 111 held-out questions required')
    old=json.loads((Path(__file__).resolve().parents[1]/'tests/blind/questions.json').read_bytes())
    prior={norm(r['query']) for r in old};seen=set();pairs=set();samples=set();publicRows=[];answerRows=[]
    for row in rows:
        require(set(row)=={'unit','kind','prompt','sampleId','author','expected','rubric'},'unexpected or missing authored fields')
        key=row['unit'],row['kind'];prompt=row['prompt'];normalized=norm(prompt)
        require(key[0] in EXPECTED and key[1] in TYPES and key not in pairs,'duplicate/unknown unit and question type')
        require(normalized and normalized not in prior and normalized not in seen,'reused/empty question')
        require(row['author'] not in {None,'',solver,*implementers},'question author cannot be the solver or implementer')
        require(isinstance(row['sampleId'],str) and row['sampleId'].strip() and row['expected'].strip(),'missing distinct unseen sample provenance or key')
        require(row['sampleId'] not in samples,'sample id reused');samples.add(row['sampleId'])
        rubric=row['rubric'];require(isinstance(rubric,dict) and set(rubric)==set(SCORES) and all(isinstance(v,str) and v.strip() for v in rubric.values()),'rubric needs four written scoring conditions')
        qid=secrets.token_hex(12);pairs.add(key);seen.add(normalized)
        publicRows.append(dict(id=qid,prompt=prompt));answerRows.append(dict(id=qid,**row))
    require(pairs=={(u,t) for u in EXPECTED for t in TYPES},'coverage is not 37 × 3')
    random.SystemRandom().shuffle(publicRows);pub=serial(dict(revision=revision,questions=publicRows))
    prv=serial(dict(revision=revision,questionSetSHA256=digest(pub),holdoutExaminedBy=curator,declaredImplementers=sorted(implementers),solver=solver,weights=SCORES,answers=answerRows,verdict='NOT_SIGNED'))
    write_exclusive(private,prv,True);write_exclusive(public,pub);return digest(pub),digest(prv)

def collect_answers(question_bytes,answers,revision):
    checkout(revision);questions=json.loads(question_bytes);source={q['id'] for q in questions['questions']}
    require(questions['revision']==answers.get('revision')==revision and answers.get('questionSetSHA256')==digest(question_bytes),'wrong candidate or question set')
    rows=answers['responses'];require(len(rows)==len(source)==111 and {q['id'] for q in rows}==source,'missing/duplicate answers')
    require(all(isinstance(q.get('response'),str) and q['response'].strip() for q in rows),'empty answer')
    return {'revision':revision,'responses':111,'answerSHA256':digest(serial(answers)),'status':'ANSWERS_FROZEN_AWAITING_JUDGES'}

def blind_scores(private,questions,answers,marks):
    frozen=collect_answers(questions,answers,private['revision'])
    require(private['questionSetSHA256']==digest(questions) and marks.get('answerSHA256')==frozen['answerSHA256'] and marks.get('revision')==private['revision'],'not the frozen questions and answers')
    authors={r['author'] for r in private['answers']};judge=marks.get('judge')
    require(judge and judge not in {private['solver'],*private['declaredImplementers'],*authors},'judge must be independent of authors, implementation and solver')
    ids={r['id'] for r in private['answers']};rows=marks['grades']
    require(len(ids)==len(rows)==111 and ids=={r['id'] for r in rows},'missing/duplicate grade')
    rejected=[]
    for r in rows:
        points=r.get('points',{});require(set(points)==set(SCORES) and all(type(v) is int and 0<=v<=SCORES[k] for k,v in points.items()),'score outside frozen rubric')
        require(type(r.get('fabricated')) is bool and isinstance(r.get('evidence'),str) and r['evidence'].strip(),'must assess fabrication and cite raw grading record')
        if r['fabricated'] or sum(points.values())<80:rejected.append(r['id'])
    return dict(judge=judge,graded=len(rows),rejected=rejected,status='RETURN_FOR_REVIEW' if rejected else 'NEEDS_INDEPENDENT_SIGNOFF')

def visual_player(sheet):
    # Only tool-generated random IDs, integer frame count and numeric rate are placed into inline data.
    payload=[dict(pair=r['pair'],frames=r['frames'],fps=r['fps']) for r in sheet]
    return """<!doctype html><html lang="en"><meta charset="utf-8"><title>Blind sequence viewer</title>
<style>body{font:16px/24px system-ui;background:#23252b;color:white}h1{margin:16px 0;line-height:40px}button,input,select{font:inherit}img{display:block;margin:12px 0}</style>
<h1>Sequence viewer</h1><label>Pair <select id="pair"></select></label> <label>Side <select id="side"><option>A</option><option>B</option></select></label>
<button id="play" disabled>Play</button> <label>Frame <input type="range" id="seek" min="0" value="0"></label> <output id="status"></output><div id="view"></div>
<script>
const sets=PAYLOAD,el=id=>document.getElementById(id);let epoch=0,ready=[],playing=false,job=0;
for(const s of sets)el('pair').add(new Option(s.pair,s.pair));
function stop(){playing=false;cancelAnimationFrame(job);el('play').textContent='Play'}
function show(i){const s=sets[el('pair').selectedIndex];el('seek').value=i;el('view').replaceChildren(ready[i]);el('status').textContent=(i+1)+' / '+s.frames+' · '+s.fps+' fps';}
async function load(){stop();const n=++epoch,s=sets[el('pair').selectedIndex],side=el('side').value;ready=[];el('view').replaceChildren();el('play').disabled=el('seek').disabled=true;el('status').textContent='Loading';
 try{const imgs=await Promise.all(Array.from({length:s.frames},(_,i)=>new Promise((ok,bad)=>{const im=new Image;im.onload=()=>ok(im);im.onerror=bad;im.src=s.pair+'/'+side+'/'+('000'+i).slice(-4)+'.png';})));if(epoch!==n)return;ready=imgs;el('seek').max=s.frames-1;show(0);el('play').disabled=el('seek').disabled=false}
 catch(e){if(epoch===n)el('status').textContent='Missing frame; do not rate'}}
el('play').onclick=()=>{if(playing){stop();return}playing=true;el('play').textContent='Pause';const s=sets[el('pair').selectedIndex],i0=Number(el('seek').value),base=i0>=s.frames-1?0:i0,origin=performance.now();const step=now=>{const i=Math.min(s.frames-1,base+Math.floor(Math.max(0,now-origin)*s.fps/1000));show(i);if(i===s.frames-1)stop();else job=requestAnimationFrame(step)};step(origin)};
el('seek').oninput=()=>{stop();show(Number(el('seek').value))};el('side').onchange=el('pair').onchange=load;load();
</script></html>""".replace('PAYLOAD',json.dumps(payload))

def visual(src,public,private,revision):
    from PIL import Image
    from io import BytesIO
    checkout(revision);public,private=private_and_public(public,private);pairs=src['pairs']
    require(pairs and len({r['case'] for r in pairs})==len(pairs),'need unique case IDs')
    require(src.get('rateBy') and len(set(src['rateBy']))==len(src['rateBy'])==2 and not(set(src['rateBy'])&set(src.get('implementers',[]))),'two independent raters outside implementation')
    buf=BytesIO();key=[];sheet=[]
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for item in pairs:
            choices=[('baseline',item['baselineFrames']),('candidate',item['candidateFrames'])]
            require(item['fps']>0 and len(choices[0][1])==len(choices[1][1])>=2,'same positive fps and at least two ordered frames per group')
            random.SystemRandom().shuffle(choices);pid=secrets.token_hex(8);dims=None;sourceHashes=[]
            for code,(label,files) in zip('AB',choices):
                hashes=[]
                for j,fn in enumerate(files):
                    raw=Path(fn).read_bytes();im=Image.open(BytesIO(raw))
                    require(im.format=='PNG' and getattr(im,'n_frames',1)==1,'export one lossless PNG per original frame')
                    mode='RGBA';m=im.convert(mode);require(dims in (None,m.size),'A and B need the same viewport');dims=m.size
                    # Do not hand out source names, text/EXIF or reviewer-only labels. Preserve visible pixels and alpha.
                    stamped=Image.frombytes(mode,m.size,m.tobytes());o=BytesIO();stamped.save(o,format='PNG')
                    name=f'{pid}/{code}/{j:04d}.png';z.writestr(name,o.getvalue());hashes.append(dict(original=digest(raw),rgba=digest(m.tobytes())))
                sourceHashes.append(dict(letter=code,side=label,frames=hashes))
            sheet.append(dict(pair=pid,frames=len(choices[0][1]),fps=item['fps'],viewport=dims))
            key.append(dict(pair=pid,case=item['case'],mapping=sourceHashes))
        z.writestr('index.html',visual_player(sheet))
        z.writestr('score-sheet.json',serial(dict(revision=revision,dimensions=DIMENSIONS,range=[1,5],pairs=sheet)))
    pub=buf.getvalue();prv=serial(dict(revision=revision,reviewPackSHA256=digest(pub),pairs=key,rateBy=src['rateBy'],implementers=src.get('implementers',[]),status='NOT_SIGNED'))
    write_exclusive(private,prv,True);write_exclusive(public,pub);return digest(pub),digest(prv)

def scores(mapping,reports):
    judges={r.get('rater') for r in reports};require(len(reports)==len(judges)==2 and judges==set(mapping['rateBy']) and not(judges&set(mapping['implementers'])),'two separately assigned independent raters required')
    keys={(p['pair'],letter) for p in mapping['pairs'] for letter in 'AB'};charts=[]
    for r in reports:
        require(r.get('packSHA256')==mapping['reviewPackSHA256'] and r.get('revision')==mapping['revision'],'wrong visual dataset or revision')
        rows=r['ratings'];chart={(v['pair'],v['letter']):v['scores'] for v in rows}
        require(len(rows)==len(keys) and set(chart)==keys,'missing/duplicate rating')
        require(all(set(a)==set(DIMENSIONS) and all(type(x)==int and 1<=x<=5 for x in a.values()) for a in chart.values()),'every dimension needs an integer 1–5')
        charts.append(chart)
    discrep=[];means=[]
    for p in mapping['pairs']:
        letter=next(r['letter'] for r in p['mapping'] if r['side']=='candidate');k=(p['pair'],letter)
        means.append(dict(case=p['case'],mean=sum(sum(c[k].values()) for c in charts)/10))
        for l in 'AB':
            for d in DIMENSIONS:
                a,b=(c[(p['pair'],l)][d] for c in charts)
                if abs(a-b)>=2:discrep.append(dict(pair=p['pair'],letter=l,dimension=d))
    return dict(candidateMeans=means,reinspectRawFrames=discrep,status='RETURN_FOR_REVIEW' if discrep or min(r['mean'] for r in means)<3 else 'NEEDS_INDEPENDENT_SIGNOFF')

def main():
    ap=argparse.ArgumentParser(description=__doc__);subs=ap.add_subparsers(dest='action',required=True)
    for name in ('prepare-blind','prepare-visual'):
        p=subs.add_parser(name);p.add_argument('--source',type=Path,required=True);p.add_argument('--public',type=Path,required=True);p.add_argument('--private',type=Path,required=True);p.add_argument('--revision',required=True)
        if name=='prepare-blind':p.add_argument('--implementer',action='append',required=True);p.add_argument('--solver',required=True)
    p=subs.add_parser('verify-responses');p.add_argument('--questions',type=Path,required=True);p.add_argument('--answers',type=Path,required=True);p.add_argument('--revision',required=True)
    p=subs.add_parser('verify-grades');p.add_argument('--private',type=Path,required=True);p.add_argument('--questions',type=Path,required=True);p.add_argument('--answers',type=Path,required=True);p.add_argument('--marks',type=Path,required=True)
    p=subs.add_parser('compare-ratings');p.add_argument('--mapping',type=Path,required=True);p.add_argument('--ratings',type=Path,nargs=2,required=True)
    a=ap.parse_args();read=lambda p:json.loads(p.read_bytes())
    if a.action=='prepare-blind':res=blind(read(a.source),a.public,a.private,a.revision,set(a.implementer),a.solver)
    elif a.action=='prepare-visual':res=visual(read(a.source),a.public,a.private,a.revision)
    elif a.action=='verify-responses':res=collect_answers(a.questions.read_bytes(),read(a.answers),a.revision)
    elif a.action=='verify-grades':res=blind_scores(read(a.private),a.questions.read_bytes(),read(a.answers),read(a.marks))
    else:res=scores(read(a.mapping),[read(p) for p in a.ratings])
    print(json.dumps(res,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
