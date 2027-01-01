"""Inspect ten named RWTH wind WAVs and retain the distinct PCM inputs. Do not multiply them by cutting into pseudo-independent clips."""
import argparse,hashlib,io,json,wave,zipfile
from pathlib import Path
DIGEST='d32bfa809ce4ab759613ce1abab3027a4e5e428b2e972d65dce1f389114cc222'
def prepare(archive,out):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=DIGEST:raise ValueError('expected RWTH wind database v1.0')
    out.mkdir(parents=True,exist_ok=False);clips=[];seen={};duplicates=[]
    with zipfile.ZipFile(archive) as z:
        rights=z.read('license.txt')
        if b'MIT License' not in rights or b'RWTH Aachen University' not in rights:raise ValueError('missing primary source grant')
        (out/'LICENSE.txt').write_bytes(rights)
        for member in sorted(z.namelist()):
            if not member.endswith('.wav') or not member.startswith(('audio_booth/','outdoors/')):continue
            k=member[:-4].replace('/','-');dest=out/(k+'.wav')
            raw=z.read(member)
            with wave.open(io.BytesIO(raw),'rb') as w:
                pcm=w.readframes(w.getnframes());digest=hashlib.sha256(w.getframerate().to_bytes(4,'little')+pcm).hexdigest()
            if digest in seen:
                duplicates.append(dict(alias=member,identicalTo=seen[digest],pcmRateSHA256=digest));continue
            seen[digest]=member
            with dest.open('xb') as f:f.write(raw)
            clips.append(dict(id=k,label='wind',group='RWTH-2014-mock-phone-study',device='lab-mock-phone',file=dest.name))
    if len(clips)+len(duplicates)!=10:raise ValueError('expected ten named original mono inputs')
    (out/'manifest.json').write_text(json.dumps({'clips':clips,'skippedExactDuplicates':duplicates},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();prepare(a.archive,a.out)
