import json
import re
from pathlib import Path
from tools.routing import read, ROOT


def catalog():
    file = ROOT/'knowledge/decision/diagnostics.jsonl'
    if not file.exists():
        return read('knowledge/decision/diagnostics.json')
    return [json.loads(line) for line in file.read_text('utf8').splitlines()]


def numeric_evidence(cause, query):
    """Prefer explicit contradictions between observed quantities to generic labels."""
    if cause=='尾帧重复' and re.search(r'循环|每圈|下一轮|周期',query):
        if re.search(r'(?<!\d)(\d+)\s*[,，、→]\s*\1\s*[,，、→]\s*0(?!\d)',query):
            return ['周期归零前出现相同帧号']*3
    if cause=='图集旋转错误':
        sizes=re.findall(r'(\d+)\s*[×xX*]\s*(\d+)',query)
        if any((b,a) in sizes and a!=b for a,b in sizes):
            return ['打包前后宽高互换']*2
    if cause=='调色板越界':
        count = re.search(r'(\d+)\s*(?:个|根|项|块)?(?:骨骼|关节|骨)?矩阵',query)
        indices = re.findall(r'(?:索引|下标|编号|index)\D{0,6}(\d+)', query,re.I)
        if count and any(int(i)>=int(count[1]) for i in indices):
            return ['引用索引不小于上传矩阵数']*3
    if cause=='根位移重复':
        distances = [float(x) for x in re.findall(r'(\d+(?:\.\d+)?)\s*(?:米|m(?![a-z]))',query,re.I)]
        if any(distances.count(d)>=2 and d>0 and 2*d in distances for d in distances):
            return ['同方向位移叠加为两倍']*3
    if cause=='速度突变' and re.search('每隔|等间隔|等时|固定步长',query):
        angles = [float(x) for x in re.findall(r'(-?\d+(?:\.\d+)?)\s*[°度]',query)]
        slopes = [b-a for a,b in zip(angles,angles[1:])]
        if len(slopes)>=3 and max(slopes)!=min(slopes):
            return ['等间隔角度差发生变化']*2
    return []


def diagnose(domain, query):
    ranked = []
    for case in catalog():
        if case['domain'] != domain:
            continue
        evidence = []
        for pattern in case['patterns']:
            hit = re.search(pattern, query, re.I)
            if hit and hit[0] not in evidence:
                evidence.append(hit[0])
        numeric = numeric_evidence(case['cause'], query)
        if evidence or numeric:
            ranked.append(dict(score=len(evidence)+len(numeric),evidence=evidence+numeric[:1],**{
                key:case[key] for key in ('cause','source','experiment','alternative','fix','retest')}))
    ranked.sort(key=lambda c:-c['score'])
    missing = not ranked or ranked[0]['score'] < read('routes/rules.yaml')['minScore']
    if re.search(r'(没有|没保留|缺少|未提供|没拿到|无从|不清楚|没法)[^，。；]{0,16}(前后|记录|过程|证据|连续|对照|轨迹|信息|素材|片段|日志|复现)|只[^，。；]{0,8}(一段描述|最终合成|口头|单帧截图|静态图)',query):
        missing = True
    if re.search(r'没有.{0,8}(录屏|日志|截图|素材|数据)|仅有.{0,4}(一张|静态)|只[有留剩].{0,10}(描述|截图|一张.{0,4}(图|照)|口述|反馈)|无法复现|信息不足|看不到当时|缺少.{0,4}记录|没录到|说不清|没记下', query):
        missing = True
    request = {'frame':'提供异常前后帧号、时间戳、透明边缘截图和资源代次。',
               '2d':'提供触发输入、前后两次局部姿态、约束与插槽顺序。',
               '3d':'提供绑定姿态、轨道及同一时刻的 CPU 和 GPU 顶点。'}
    return {'status':'补证' if missing else '候选','candidates':ranked[:3],
            'next':request[domain] if missing else ranked[0]['experiment']}


def select(spec):
    options = []
    budget = spec.get('budgetBytes')
    for entry in read('routes/rules.yaml')['candidates']:
        sample = spec.get('measurements',{}).get(entry['id'],{})
        reject = []
        absent = sorted(set(entry['requires'])-set(spec['assets']))
        features = sorted(set(spec['features'])-set(entry['features']))
        if absent:
            reject.append('缺素材 '+','.join(absent))
        if features:
            reject.append('不支持 '+','.join(features))
        peak = sample.get('peakBytes')
        if budget is not None and peak is not None and peak>budget:
            reject.append('超内存预算')
        status = '排除' if reject else ('待测' if None in (budget,peak,sample.get('p95Ms')) else '可选')
        options.append(dict(**entry,status=status,reasons=reject,measurement=sample,
                            next='同一设备与画质下测峰值和 P95，复放用户要求的交互。'))
    return sorted(options,key=lambda c: (['可选','待测','排除'].index(c['status']),
                  c['measurement'].get('p95Ms',float('inf')),-c['edit']))


def evaluate(output=Path('out/diagnosis.json'),suite='blind'):
    questions = read(f'tests/{suite}/questions.json')
    predictions = {q['id']:diagnose(q['domain'].lower(),q['query']) for q in questions}
    answers = read(f'tests/{suite}/answers.json')
    if len(predictions)!=27 or list(answers.values()).count('补证')!=3 or predictions.keys()!=answers.keys() or \
            set(answers.values())!={r['cause'] for r in catalog()}|{'补证'}:
        raise ValueError('blind suite coverage')
    first = top = missing = 0
    for key,result in predictions.items():
        labels = [c['cause'] for c in result['candidates']] if result['status']=='候选' else []
        truth = answers[key]
        if truth=='补证':
            missing += int(result['status']=='补证' and bool(result['next']))
        else:
            first += int(truth in labels[:1])
            top += int(truth in labels)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(dict(first=first,top3=top,missing=missing,predictions=predictions),
                                 ensure_ascii=False,indent=2)+'\n','utf8')
    print(f'diagnosis: first={first}/24 top3={top}/24 missing={missing}/3')
    return int(first<20 or top<23 or missing!=3)
