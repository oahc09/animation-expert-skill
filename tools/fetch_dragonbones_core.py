"""Fetch only the pinned MIT DragonBones TypeScript core, verifying every source blob against its fixed commit tree. No media or third-party runtime is vendored."""
import argparse,concurrent.futures,hashlib,json
from pathlib import Path
from urllib.request import urlopen,Request
COMMIT='07615912ecb360437bc2eb7506cce46f49347094'
REPO='DragonBones/DragonBonesJS'
def get(url):return urlopen(Request(url,headers={'User-Agent':'Animation-Expert-Reference'}),timeout=45).read()
def gitblob(x):return hashlib.sha1(f'blob {len(x)}\0'.encode()+x).hexdigest()
def run(dest):
    dest.mkdir(parents=True,exist_ok=True);url=f'https://raw.githubusercontent.com/{REPO}/{COMMIT}/'
    tree=json.loads(get(f'https://api.github.com/repos/{REPO}/git/trees/{COMMIT}?recursive=1'))
    if tree.get('truncated'):raise ValueError('incomplete pinned tree')
    entries={e['path']:e for e in tree['tree'] if e['type']=='blob'}
    def materialize(path):
        target=dest/path;x=target.read_bytes() if target.exists() else get(url+path)
        if gitblob(x)!=entries[path]['sha']:raise ValueError('unexpected blob '+path)
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(x);return {'path':path,'gitBlob':entries[path]['sha']}
    meta=[materialize(p) for p in ['DragonBones/tsconfig.json','LICENSE']]
    cfg=json.loads((dest/'DragonBones/tsconfig.json').read_text());paths=['DragonBones/'+p.removeprefix('./') for p in cfg['files']]
    if len(paths)!=37 or not all(p.startswith('DragonBones/src/dragonBones/') and p.endswith('.ts') and '..' not in p for p in paths):raise ValueError('unexpected core manifest')
    with concurrent.futures.ThreadPoolExecutor(6) as ex:files=list(ex.map(materialize,paths))
    (dest/'verified.json').write_text(json.dumps(dict(repository=REPO,commit=COMMIT,licenseBlob=meta[1]['gitBlob'],files=files),indent=2)+'\n')
    print('verified',len(files),'official core source files')
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--dest',required=True,type=Path);a=c.parse_args();run(a.dest)
