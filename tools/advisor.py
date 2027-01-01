"""Portable commands for the knowledge and analysis package."""
import argparse
import json
from pathlib import Path
from tools.routing import route
from tools.decision import diagnose, select


def main():
    cli=argparse.ArgumentParser()
    commands=cli.add_subparsers(dest='command',required=True)
    commands.add_parser('route').add_argument('query')
    diag=commands.add_parser('diagnose')
    diag.add_argument('domain',choices=['frame','2d','3d'])
    diag.add_argument('query')
    commands.add_parser('select').add_argument('spec',type=Path)
    track=commands.add_parser('reconstruct')
    track.add_argument('manifest',type=Path)
    track.add_argument('--out',type=Path,required=True)
    check=commands.add_parser('verify')
    check.add_argument('--case',choices=list('ABCD'),required=True)
    for field in ('reference','actual','out'):
        check.add_argument('--'+field,type=Path,required=True)
    from tools import rig_commands
    from tools import capability_advisor
    capability_advisor.register(commands)
    rig_commands.register(commands)
    args=cli.parse_args()
    if args.command=='capability':return capability_advisor.run(args)
    if args.command in rig_commands.COMMANDS:
        return rig_commands.run(args,cli)
    if args.command=='route':
        print(route(args.query))
    elif args.command=='reconstruct':
        from tools.trackfit import reconstruct
        return reconstruct(args.manifest,args.out)
    elif args.command=='verify':
        from tools.verification import verify
        return verify(args.case,args.reference,args.actual,args.out)
    else:
        result=(diagnose(args.domain,args.query) if args.command=='diagnose'
                else select(json.loads(args.spec.read_bytes())))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
