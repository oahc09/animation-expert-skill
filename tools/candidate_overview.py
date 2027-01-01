"""Render unsigned host capability and external gates from the canonical manifest, not stale estimates."""
import argparse,json
from pathlib import Path
from collections import Counter
from tools.candidate_release import REQUIRED
ROOT=Path(__file__).resolve().parents[1]
def render(doc):
 rows=doc['gates'];assert set(r['id'] for r in rows)==REQUIRED and len(rows)==49
 labels={'READY_FOR_REVIEW':'主机就绪，待独立复核','PARTIAL':'部分','NOT_RUN':'未运行','FAIL':'未通过'}
 def clean(s):return s.replace('|','／').replace('\n',' ')
 def a(path,label):return f'[{label}](../{path})'
 lines=['# 动画技能包 v1.0.1：当前验收账本','', '本页由实际候选清单生成。**主机就绪不等于正式签收。** 要复现某次状态，固定仓库提交并在该提交重跑；不要拿主机、软件渲染器或合成输入冒充物理设备/独立验收。','']
 for scope,group in [('unit','37 个能力单元'),('case','12 个集成案例')]:
  selected=[r for r in rows if r['scope']==scope];counts=Counter(r['verdict'] for r in selected)
  lines+=['## '+group,'','；'.join(f'{label} {counts[k]}' for k,label in labels.items())+'。','', '| ID | 状态 | 已实测的边界 | 仍需处理 | 证据 |','|---|---|---|---|---|']
  for r in selected:
   refs=list(dict.fromkeys(r.get('additionalEvidence',[])+([r['record']] if r.get('record') else [])))
   docs=[v for v in refs if v.startswith('docs/')];records=[v for v in refs if not v.startswith('docs/')]
   picks=([a(v,'说明'+(str(i+1) if len(docs)>1 else '')) for i,v in enumerate(docs)]+[a(v,'数据'+str(i+1)) for i,v in enumerate(records) if v.endswith(('.json','.csv'))]) or [a(v,'记录') for v in refs[:1]]
   lines.append('| '+' | '.join([r['id'],labels[r['verdict']],clean(r['hostResult']),clean(r['next']),' · '.join(picks) or '暂缺'])+' |')
  lines+=['']
 ext=doc['independent']
 lines+=['## 独立验收','',f"当前清单登记：物理设备 {len(ext['devices'])}、盲题 {len(ext['blind'])}、独立视觉评审人 {len(ext['visualReviewers'])}；模型审查记录{'已提供（仍需独立核对）' if ext['modelReview'] else '未提供'}。",'','核验：`python animctl release-check --manifest release-manifest.v1.0.1.json`。退出 3 表示仍未签收，退出 1 是缺失、无效或不一致。','', '再生成：`python -m tools.candidate_overview --write`；`--check` 验证当前页与清单一致。']
 return '\n'.join(lines)+'\n'
def main():
 parser=argparse.ArgumentParser();g=parser.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=parser.parse_args()
 src=ROOT/'release-manifest.v1.0.1.json';out=ROOT/'docs/v1.0.1-live-gates-2027-01-01.md';wanted=render(json.loads(src.read_text()))
 if args.check:return 0 if out.exists() and out.read_text()==wanted else 1
 if args.write:out.write_text(wanted)
 else:print(wanted,end='')
 return 0
if __name__=='__main__':raise SystemExit(main())
