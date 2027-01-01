"""Freeze a geometry-only proposal; never load a separate scoring key or replace a differing prediction."""
import argparse,json
from pathlib import Path
from tools.quad_sections import predict

def freeze(geometry,output):
    data=predict(json.loads(geometry.read_text()))
    if output.exists():
        if json.loads(output.read_text())!=data:raise ValueError('different frozen result exists; choose a new output')
        return
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as fd:json.dump(data,fd);fd.write('\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('geometry',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args();freeze(args.geometry,args.output)
