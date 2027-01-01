"""Extract explicitly bounded, unaltered glTF node TRS samplers for C++ budget testing.
Skin/mesh/material and shape-key animation are not silently promoted to supported channels.
"""
import argparse,json,struct,subprocess
from pathlib import Path
from tools.robot_motion import load,SHA

def run(asset,exe,out):
    out.mkdir(parents=True,exist_ok=True);g,_=load(asset);raw=asset.read_bytes()
    jlen=struct.unpack_from('<I',raw,12)[0];binary=raw[28+jlen:]
    docs={k:g[k] for k in ('asset','scene','scenes','nodes','buffers','bufferViews','accessors')}
    for node in docs['nodes']:
        node.pop('mesh',None);node.pop('skin',None);node.pop('weights',None)
    for name in ('Walking','WalkJump'):
        import copy
        doc=copy.deepcopy(docs);a=copy.deepcopy(next(a for a in g['animations'] if a['name']==name))
        initial=len(a['channels']);a['channels']=[c for c in a['channels'] if c['target']['path'] in ('translation','rotation','scale')]
        doc['animations']=[a];js=json.dumps(doc,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
        p=out/(name+'-trs.glb');p.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(js)+len(binary))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(binary),b'BIN\0')+binary)
        report=out/(name+'-budget.json');subprocess.run([str(exe.resolve()),str(p),str(report)],check=True)
        r=json.loads(report.read_text());r.update(inputSHA256=SHA,removedNonTRSTracks=initial-len(a['channels']))
        report.write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True,type=Path);p.add_argument('--executable',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args();run(a.asset,a.executable,a.out)
