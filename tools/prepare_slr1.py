"""Prepare only the official OpenSLR SLR1 Hebrew yes/no speech archive as a local negative-only evaluation."""
import argparse,hashlib,json,re,tarfile
from pathlib import Path
DIGEST='c3f49e0cca421f96b75b41640749167b52118f232498667ca7a5f9416aef8e73'
def prepare(archive,out):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=DIGEST:raise ValueError('expected the pinned official SLR1 archive')
    out.mkdir(parents=True,exist_ok=False);clips=[]
    with tarfile.open(archive,'r:gz') as tar:
        for member in sorted(tar,key=lambda m:m.name):
            if not member.isfile() or not re.fullmatch(r'waves_yesno/(?:[01]_){7}[01]\.wav',member.name):continue
            name=Path(member.name).name
            with (out/name).open('xb') as f:f.write(tar.extractfile(member).read())
            clips.append(dict(id=Path(name).stem,file=name,label='speech',group='anonymous-SLR1-speaker',device=None))
    if len(clips)!=60:raise ValueError('expected all sixty different originals')
    (out/'manifest.json').write_text(json.dumps(dict(source='https://www.openslr.org/1/',clips=clips),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();prepare(a.archive,a.out)
