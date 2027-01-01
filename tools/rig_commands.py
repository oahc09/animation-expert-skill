"""Shared CLI contract for the repository and the isolated installable advisor."""
from pathlib import Path

BINDING=('inspect-mask','propose-rig','solve-weights','deform-sweep','bake-correctives','solve-volume','compare-deform','fit-silhouette','fit-mesh-rig')
COMMANDS=('fit-human-rig','atlas-region','apply-correctives','fit-four-foot-rig','bind-accessory','sample-slots','character-contact','vector-ops','import-check','inspect-slot',*BINDING)

def register(commands):
    human=commands.add_parser('fit-human-rig',help='Upright human A or T pose: use separately measured limb, torso and neck sections; decline ambiguous inputs')
    human.add_argument('--pose',choices=['a','t'],default='a',help='explicit upright pose contract; A and horizontal T use different section evidence')
    human.add_argument('--geometry',type=Path,required=True);human.add_argument('--resolution',type=int,default=48);human.add_argument('--pins',type=Path);human.add_argument('--out',type=Path,required=True)
    region=commands.add_parser('atlas-region',help='rebuild an authored, untrimmed DragonBones image from a named atlas bank')
    region.add_argument('manifest',type=Path);region.add_argument('--bank',required=True);region.add_argument('--name',required=True)
    region.add_argument('--auto-search',action='store_true');region.add_argument('--out',type=Path,required=True)
    correct=commands.add_parser('apply-correctives',help='apply a two-angle signed sparse corrective table to post-skin vertices')
    correct.add_argument('table',type=Path);correct.add_argument('pose',type=Path);correct.add_argument('--out',type=Path,required=True)
    quad=commands.add_parser('fit-four-foot-rig',help='Y-up +Z-forward standing quadruped: closed lower-leg contours and editable 14-joint proposal; absent support returns REVIEW')
    quad.add_argument('--method',choices=['voxel','sections','compound-sections'],default='voxel')
    quad.add_argument('--geometry',type=Path,required=True);quad.add_argument('--resolution',type=int,default=48);quad.add_argument('--pins',type=Path);quad.add_argument('--out',type=Path,required=True)
    cloth=commands.add_parser('bind-accessory',help='transfer from named donor surface groups; abstain on missing, distant or ambiguous surfaces')
    cloth.add_argument('input',type=Path);cloth.add_argument('--out',type=Path,required=True)
    sl=commands.add_parser('sample-slots',help='sample authored DragonBones 5.5 logical display lists; no texture decoding')
    sl.add_argument('input',type=Path);sl.add_argument('--animation',required=True);sl.add_argument('--frame',type=float,required=True)
    sl.add_argument('--skin',action='append',default=[]);sl.add_argument('--exclude',action='append',default=[])
    sl.add_argument('--override',action='store_true');sl.add_argument('--out',type=Path,required=True)
    char=commands.add_parser('character-contact',help='run the optional 3D host character + contact fixture');char.add_argument('--out',type=Path,required=True);char.add_argument('--render',action='store_true')
    imp=commands.add_parser('import-check',help='validate a setup-pose JSON against its named profile')
    imp.add_argument('--profiles',default='spine42,dragonbones')
    imp.add_argument('--input',type=Path,help='one JSON file (use one profile)')
    imp.add_argument('--report',type=Path,default=Path('out/coverage.json'))
    for name in ('inspect-mask','propose-rig','solve-weights','deform-sweep','bake-correctives'):
        sub=commands.add_parser(name,help='offline, authored layered rigging fixture or compatible grid')
        sub.add_argument('--case',choices=['lamb'],default='lamb')
        sub.add_argument('--input',type=Path)
        if name in ('inspect-mask','propose-rig'):
            sub.add_argument('--input-mask',type=Path,help='explicit grayscale/alpha silhouette instead of labeled grid')
        sub.add_argument('--out',type=Path,default=Path('out/binding')/(name+'.json'))
        if name in ('solve-weights','deform-sweep','bake-correctives'):
            sub.add_argument('--methods',default='graph,heat,bbw' if name!='bake-correctives' else 'bbw')
        if name in ('deform-sweep','bake-correctives'):
            sub.add_argument('--angles',default='20,50,80')
    for name in ('solve-volume','compare-deform'):
        sub=commands.add_parser(name,help='run authored volume/planar cases; write report and comparison')
        sub.add_argument('--out',type=Path,required=True)
    vector=commands.add_parser('vector-ops',help='compile literal polygon rings into editable boolean/morph/repeater output')
    vector.add_argument('input',type=Path);vector.add_argument('--out',type=Path,required=True)
    mesh=commands.add_parser('fit-mesh-rig',help='fit a named tree inside an unlabelled triangle soup; writes an editable candidate or REVIEW')
    mesh.add_argument('--geometry',type=Path,required=True,help='JSON list of triangles, with 3 XYZ positions per triangle')
    mesh.add_argument('--template',type=Path,required=True,help='JSON named tree with normalized XYZ priors')
    mesh.add_argument('--pins',type=Path,help='optional JSON stable joint name to exact input-space XYZ')
    mesh.add_argument('--rigid-connectors',action='store_true',help='Y-up mechanical biped: refine neck/head only when one actual rigid connector is supported; abstains on continuous bodies')
    mesh.add_argument('--upright-trunk',action='store_true',help='explicitly declared upright biped canonical axes; never mirror a missing limb')
    mesh.add_argument('--resolution',type=int,default=48);mesh.add_argument('--out',type=Path,required=True)
    fit=commands.add_parser('fit-silhouette',help='match a named rest template to an explicit alpha/grayscale silhouette')
    fit.add_argument('--mask',type=Path,required=True);fit.add_argument('--template',type=Path,required=True)
    fit.add_argument('--out',type=Path,required=True)
    diag=commands.add_parser('inspect-slot',help='diagnose evidence on both sides of one attachment transition')
    diag.add_argument('trace',type=Path)
    diag.add_argument('--out',type=Path,required=True)


def run(args,cli):
    import json
    try:
        if args.command=='fit-human-rig':
            from tools.human_junctions import predict
            if args.pose=='t':from tools.human_horizontal_pose import predict
            r=predict(json.loads(args.geometry.read_bytes()),args.resolution,pins=json.loads(args.pins.read_bytes()) if args.pins else None)
            args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(r,indent=2)+'\n')
            return 0 if r['decision']=='CANDIDATE' else 3
        if args.command=='atlas-region':
            from tools.db_atlas import extract
            img=extract(args.manifest,args.bank,args.name,args.auto_search);args.out.parent.mkdir(parents=True,exist_ok=True);img.save(args.out,format='PNG');return 0
        if args.command=='apply-correctives':
            from tools.pose_correctives import apply
            v=json.loads(args.pose.read_bytes());pts,status=apply(json.loads(args.table.read_bytes()),v['angles'],v['points'],v['localRadians'])
            args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(dict(status=status,points=pts.tolist()))+'\n')
            return 3 if status=='OUTSIDE_AUTHORED_RANGE' else 0
        if args.command=='fit-four-foot-rig':
            geometry=json.loads(args.geometry.read_bytes())
            if args.method in ('sections','compound-sections'):
                import numpy as np
                from tools.quad_sections import predict
                if args.method=='compound-sections':from tools.compound_hoof import predict
                if args.pins:raise ValueError('sections is a geometry-only proposal; use voxel to apply pins')
                tri=np.asarray(geometry,dtype=float)
                if tri.ndim!=3 or tri.shape[1:]!=(3,3) or len(tri)==0 or not np.isfinite(tri).all():raise ValueError('expected finite list of 3 XYZ vertices per triangle')
                r=predict(tri)
            else:
                from tools.quad_template import predict
                r,landmarks=predict(geometry,args.resolution,pins=json.loads(args.pins.read_bytes()) if args.pins else None)
                r['supportLandmarks']=landmarks
            args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(r,indent=2)+'\n')
            return 0 if r['decision']=='CANDIDATE' else 3
        if args.command=='bind-accessory':
            from tools.garment_transfer import transfer
            d=json.loads(args.input.read_bytes());rows=transfer(d['points'],d['vertices'],d['triangles'],d['weights'],d['donorGroups'],d['allowedDonors'],d['maxGap'])
            args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(rows,indent=2)+'\n')
            return 0 if all(row['status']=='BOUND' for row in rows) else 3
        if args.command=='sample-slots':
            from tools.db_display_lists import compile_slots
            try:
                program=compile_slots(json.loads(args.input.read_text('utf8')),args.animation)
                result=program.sample(args.frame,args.skin,args.exclude,args.override)
            except (ValueError,TypeError,KeyError) as e:cli.error(str(e))
            args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');return 0
        if args.command=='character-contact':
            from tools.articulated_body_case import run as contact
            contact(args.out,render=args.render);return 0
        if args.command=='vector-ops':
            import json
            from tools.vector_shapes import boolean,match,repeat,filled
            d=json.loads(args.input.read_text());op=d['operation']
            if op=='match':v=match(d['left'],d['right'],d.get('samples',48),d.get('mapping'))
            elif op=='repeat':v=repeat(filled(d['left']),d['copies'],d['offset'],d['step'],d['angle'],d['startAlpha'],d['endAlpha'],d.get('anchor',[0,0]))
            else:v=boolean(d['left'],d['right'],op)
            args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps({'operation':op,'output':v},indent=2)+'\n');return 0
        if args.command=='fit-mesh-rig':
            import json
            from tools.mesh_rig import fit
            geometry=json.loads(args.geometry.read_text())
            result=fit(geometry,json.loads(args.template.read_text()),args.resolution,json.loads(args.pins.read_text()) if args.pins else None,args.upright_trunk or args.rigid_connectors)
            if args.rigid_connectors:
                from tools.rig_connectors import refine
                result,landmarks=refine(geometry,result);result['connectorLandmarks']=landmarks
                if landmarks['status']!='REFINED':result['decision']='REVIEW'
            args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2)+'\n')
            return 0 if result['decision']=='CANDIDATE' else 3
        if args.command=='fit-silhouette':
            from tools.rig_embedding import run_cli
            return run_cli(args)
        if args.command in ('solve-volume','compare-deform'):
            if args.command=='solve-volume':from tools.volume_case import run
            else:from tools.deform_portfolio import run
            run(args.out)
            return 0
        if args.command=='import-check':
            from tools.rig_import import run as target
            if args.input and ',' in args.profiles:cli.error('--input needs exactly one profile')
        elif args.command=='inspect-slot':
            from tools.slot_diagnosis import run as target
        else:
            from tools.layered_binding import run as target
        return target(args)
    except (OSError, ValueError, KeyError, ImportError) as err:
        cli.error(str(err))
