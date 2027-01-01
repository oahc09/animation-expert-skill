"""Build a source-only advisor bundle. Never copy the development tree wholesale."""
import argparse
import json
from pathlib import Path
import re
import zipfile
from tools.routing import ROOT,read
from tools.decision import catalog


def build(out):
    entry=(ROOT/'SKILL.md').read_text('utf8')
    name=re.search(r'^name: (.+)$',entry,re.M)[1]
    if name!='animation-expert-skill':
        raise ValueError('unexpected skill name')
    dest=out/name
    archive=out/(name+'.zip')
    if dest.exists() or archive.exists():
        raise FileExistsError('Choose a new output directory')
    dest.mkdir(parents=True)
    intro,sep,_=entry.partition('## 可执行入口')
    if not sep:
        raise ValueError('missing development entry boundary')
    intro=intro.replace('python animctl route','python -m tools.advisor route')
    intro=re.sub(r'^compatibility: .*$', 'compatibility: Python 3.10+ for routing, selection and diagnosis. Reconstruction and verification require the packages in requirements.txt.',intro,flags=re.M)
    guide="""## 独立知识与分析包

在本目录执行以下命令。路由、选型和诊断只用 Python 标准库。反推和验证需按 requirements.txt 准备依赖，验证输入目录各包含一份 trace.json 及对应原图。

- python -m tools.advisor capability "换装后围巾错位" --limit 4
- python -m tools.advisor capability "吹气响应时延" --scope physical
- python -m tools.advisor select fixtures/selection.json
- python -m tools.advisor diagnose 3d "支撑脚滑动"
- python -m tools.runtime_sources --online --out out/runtime-sources.json
- python -m tools.advisor import-check --profiles spine42,dragonbones --report out/coverage.json
- python -m tools.advisor import-check --profiles dragonbones --input fixtures/import/dragonbones-ear.dbbin --report out/ear.json
- python -m tools.advisor inspect-mask --case lamb
- python -m tools.advisor propose-rig --case lamb
- python -m tools.advisor solve-volume --out out/volume
- python -m tools.advisor fit-four-foot-rig --geometry fixtures/mesh-rig/four-foot.json --resolution 32 --out out/feet.json
- python -m tools.calibrated_sections apply proposal.json fixtures/rig/quaternius-deer-corrections.json --family "Quaternius Ultimate Animals" --out calibrated.json
- python -m tools.shape_donor_bank propose target-surface.json uncorrected.json fixtures/rig/quaternius-shape-donors.json --family "Quaternius Ultimate Animals" --out donor-corrected.json
- python -m tools.rig_control_layout calibrated.json fixtures/rig/quaternius-family-control-layout.json --family "Quaternius Ultimate Animals" --out editable.gltf
- python -m tools.track_parameter_audit freeze train.json validation.json --out frozen.json
- python -m tools.track_parameter_audit score frozen.json future.json --out independent.json
- python -m tools.paired_energy measured-protocol.json --out new-device-analysis.json
- python -m tools.shape_donor_bank propose surface.json initial-rig.json donors.json --family Studio --pins authorized-world-pins.json --out new-corrected.json
- python -m tools.track_identity authorized-first-frame-manifest.json --out new-identity-tracks.json
- python -m tools.endpoint_video_tracks authorized-frame-manifest.json --out new-tracks.json
- python -m tools.observation_guide named-observed-points.json --out new-editable-guide
- python -m tools.advisor atlas-region fixtures/wardrobe/atlas/pages.json --bank outfit --name hood --out out/hood.png
- python -m tools.advisor apply-correctives fixtures/binding/ribbon-table.json fixtures/binding/ribbon-pose.json --out out/pose.json
- python -m tools.motion3_clip --motion silent.motion3.json --bindings authorized-ranges.json --seconds 0.5
- python -m tools.advisor bind-accessory fixtures/binding/open-sleeve.json --out out/accessory.json
- python -m tools.advisor fit-human-rig --geometry authorized-a-pose.json --out out/human-rig.json
- python -m tools.advisor fit-human-rig --pose t --geometry authorized-t-pose.json --out out/horizontal-rig.json
- python -m tools.advisor fit-mesh-rig --geometry fixtures/mesh-rig/box.json --template fixtures/mesh-rig/tree.json --out out/rig.json
- python -m tools.advisor vector-ops fixtures/vector-ops/difference.json --out out/shape.json
- python -m tools.advisor sample-slots fixtures/wardrobe/dragonbones-display-lists.json --animation turn --frame 4.5 --skin winter --out out/slots.json
- python -m tools.advisor compare-deform --out out/deform
- python -m tools.advisor deform-sweep --case lamb --angles 20,50,80
- python -m tools.linked_meshes fixtures/wardrobe/linked-ribbon.json --at-us 300 --out out/linked-pose.json
- python -m tools.advisor inspect-slot fixtures/diagnosis/scarf-owner.json --out out/diagnosis.json
- python -m tools.advisor reconstruct subject.json --out out/track
- python -m tools.advisor verify --case B --reference reference/B --actual actual/B --out out/check

读取[动作打磨](knowledge/polish/README.md)和[表情与步态](knowledge/studio/README.md)了解案例。卡片中的 animctl、原生源码、测试、视频、设备采集和签收步骤属于完整开发工程，需在原工程运行。本包只附项目知识、研究来源索引及上述分析工具。项目采用 [MIT 许可](LICENSE.txt)，第三方来源保留各自条款。
"""
    (dest/'SKILL.md').write_text(intro+guide,'utf8')
    (dest/'LICENSE.txt').write_bytes((ROOT/'LICENSE').read_bytes())
    files=['tools/advisor.py','tools/decision.py','tools/routing.py','tools/trackfit.py',
           'tools/verification.py','schemas/verification.json','requirements.txt',
           'routes/intents.yaml','routes/rules.yaml','fixtures/selection.json','sources/lock.json',
           'cases/README.md','docs/animation-expert-skill_v1.0.0_Development_Plan_2026-12-28.md']
    files+=['sources/runtime-v101-lock.json','sources/v101-fixtures.json','tools/runtime_sources.py',
            'tools/dragonbones_asset.py','fixtures/import/dragonbones-ear.json','fixtures/import/dragonbones-ear.dbbin',
            'tools/rig_commands.py','tools/articulated_body.py','tools/articulated_body_case.py','tools/active_balance.py','tools/active_balance_case.py','tools/active_surface.py','requirements-articulated-host.txt','tools/db_inheritance.py','tools/source_frame_events.py','tools/motion3_clip.py','tools/linked_meshes.py','tools/spine_inheritance.py','tools/spine_constraint.py','tools/property_chain.py','fixtures/wardrobe/linked-ribbon.json','tools/rig_import.py','tools/slot_diagnosis.py','tools/layered_binding.py',
            'tools/swept_faces.py','tools/rig_connectors.py','tools/db_display_lists.py','fixtures/wardrobe/dragonbones-display-lists.json','tools/planar_binding.py','tools/planar_deform.py','tools/deform_portfolio.py','tools/volume_case.py','tools/volumetric_binding.py','tools/silhouette.py','tools/rig_embedding.py','tools/vector_shapes.py','fixtures/vector-ops/difference.json','tools/mesh_rig.py','fixtures/mesh-rig/box.json','fixtures/mesh-rig/tree.json','fixtures/binding/lamb.json',
            'fixtures/import/dragonbones-setup.json','fixtures/import/spine42-setup.json','fixtures/diagnosis/scarf-owner.json']
    files += ['tools/db_atlas.py','fixtures/wardrobe/atlas/pages.json',*['fixtures/wardrobe/atlas/'+v+'.png' for v in ('day-a','day-b','shared','local')]]
    files += ['tools/pose_correctives.py','fixtures/binding/ribbon-table.json','fixtures/binding/ribbon-pose.json','tools/quad_template.py','tools/quad_landmarks.py','tools/quad_sections.py','tools/compound_hoof.py','tools/human_junctions.py','tools/human_horizontal_pose.py','tools/garment_transfer.py','fixtures/binding/open-sleeve.json','fixtures/mesh-rig/four-foot.json']
    files += ['tools/calibrated_sections.py','tools/rig_control_layout.py','tools/shape_donor_bank.py','fixtures/rig/quaternius-shape-donors.json','fixtures/rig/quaternius-deer-corrections.json','fixtures/rig/quaternius-family-control-layout.json','tools/endpoint_video_tracks.py','tools/track_parameter_audit.py','tools/observation_guide.py','tools/confirmed_tracks.py','tools/visible_tracks.py']
    files += ['tools/track_identity.py','tools/paired_energy.py','fixtures/device/paired-energy-protocol.template.json','docs/physical-evidence-entry-2027-01-01.md']
    files += ['tools/capability_advisor.py','sources/v101-study-index.json']
    files.extend(str(p.relative_to(ROOT)) for p in (ROOT/'knowledge/v101').glob('*.json'))
    files.extend(str(p.relative_to(ROOT)) for p in (ROOT/'knowledge').glob('*/README.md'))
    for rel in files:
        src=ROOT/rel
        target=dest/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        if src.suffix in ('.dbbin','.png'):
            target.write_bytes(src.read_bytes());continue
        text=src.read_text('utf8')
        if src.suffix=='.md':
            def external(m):
                link=m[2]
                if '://' in link or (src.parent/link).resolve().is_relative_to(ROOT/'knowledge'):
                    return m[0]
                return m[1]+'（工程路径 '+link+'）'
            text=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',external,text)
            text=text.replace('diagnostics.jsonl','diagnostics.json')
        target.write_text(text,'utf8')
    topics=read('index/topics.json')
    for topic in topics:
        if not (dest/topic['card']).is_file():
            raise ValueError(topic['card'])
        for key in ('implementation','test'):
            topic['project_'+key]=topic.pop(key)
    (dest/'index').mkdir()
    for rel,data in [('index/topics.json',topics),('knowledge/decision/diagnostics.json',catalog())]:
        (dest/rel).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as package:
        for path in sorted(dest.rglob('*')):
            if path.is_file():
                package.write(path,path.relative_to(out))
    print(archive)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=ROOT/'out/skill-package')
    build(parser.parse_args().out)
