"""Shared CLI contract for the repository and the isolated installable advisor."""
from pathlib import Path

BINDING=('inspect-mask','propose-rig','solve-weights','deform-sweep','bake-correctives','solve-volume','compare-deform','fit-silhouette')
COMMANDS=('import-check','inspect-slot',*BINDING)

def register(commands):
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
    fit=commands.add_parser('fit-silhouette',help='match a named rest template to an explicit alpha/grayscale silhouette')
    fit.add_argument('--mask',type=Path,required=True);fit.add_argument('--template',type=Path,required=True)
    fit.add_argument('--out',type=Path,required=True)
    diag=commands.add_parser('inspect-slot',help='diagnose evidence on both sides of one attachment transition')
    diag.add_argument('trace',type=Path)
    diag.add_argument('--out',type=Path,required=True)


def run(args,cli):
    try:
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
