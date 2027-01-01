"""Reproduce native notices from the CMake inputs and inspect the built Android package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile

DEPS=Path('out/cpu/_deps')
NOTICE=Path('licenses/native/THIRD_PARTY_NOTICES.txt')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bundle():
    cmake='\n'.join(Path('cmake',name+'.cmake').read_text('utf8') for name in ('images','rig'))
    def read(name):
        return (DEPS/name).read_text('utf8')
    cgltf=read('cgltf_headers-src/cgltf.h')
    blocks=re.findall(r'Copyright \(c\).*?(?=\*/)',cgltf,re.S)
    if len(blocks)!=2:
        raise ValueError('review cgltf and jsmn notices')
    authors=sorted(set(re.findall(r'^// SPDX-FileCopyrightText: (.+)$',read('json_headers-src/json.hpp'),re.M)))
    texts={
        'webmproject/libwebp':read('webp_src-src/COPYING')+'\n'+read('webp_src-src/PATENTS'),
        'nothings/stb':read('stb_src-src/stb_image.h').split('ALTERNATIVE A - ')[1].split('------')[0],
        'g-truc/glm':read('glm_headers-src/copying.txt').rsplit('====\n',1)[1],
        'jkuhlmann/cgltf':'\n\n'.join(re.sub(r'^ \* ?', '',s,flags=re.M).strip() for s in blocks),
        'nlohmann/json':'\n'.join(authors)+'\n\n'+Path('licenses/json-MIT.txt').read_text('utf8')
    }
    entries=[]
    for repo,text in texts.items():
        commit=re.search(re.escape(repo)+r'/(?:tar.gz/)?([a-f0-9]{40})',cmake)[1]
        if 'Copyright' not in text or 'SOFTWARE' not in text:
            raise ValueError('missing text '+repo)
        entries.append(repo+' @ '+commit+'\n\n'+text.strip())
    return '\n\n'.join(entries)+'\n'


def check_apk(apk):
    from io import BytesIO
    from PIL import Image
    config=Path('adapters/android/build.gradle').read_text('utf8')
    version=re.search(r"ndkVersion '([0-9.]+)'",config)[1]
    ndk=Path(os.environ.get('ANDROID_HOME') or os.environ['ANDROID_SDK_ROOT'])/'ndk'/version
    files={'licenses/'+NOTICE.name:NOTICE,'licenses/NOTICE':ndk/'NOTICE',
           'licenses/NOTICE.toolchain':ndk/'NOTICE.toolchain','lamb.json':Path('cases/lamb.json')}
    for path in ('scene/sky.png','scene/stars.png','scene/stars.txt','images/atlas.png','images/quadrants.webp'):
        files[Path(path).name]=Path('fixtures',path)
    files['studio.png']=Path('fixtures/input-C/studio.png')
    for name in ('sky.png','layout.json'):
        files['frames/'+name]=Path('fixtures/input-A',name)
    hashes={k:sha(p.read_bytes()) for k,p in files.items()}
    with zipfile.ZipFile(apk) as z:
        boxes=json.loads(files['frames/layout.json'].read_text('utf8'))['boxes']
        if len(boxes)!=60:
            raise ValueError('expected 60 patches')
        with Image.open('fixtures/input-A/comets.png') as atlas:
            for i,(_,_,w,h,u,v) in enumerate(boxes):
                name=f'frames/{i}.png'
                raw=z.read('assets/'+name)
                with Image.open(BytesIO(raw)) as patch:
                    if patch.size!=(w,h) or patch.convert('RGBA').tobytes()!=atlas.crop((u,v,u+w,v+h)).tobytes():
                        raise ValueError('APK patch mismatch '+name)
                hashes[name]=sha(raw)
        assets={n[7:] for n in z.namelist() if n.startswith('assets/') and not n.endswith('/')}
        if assets!=hashes.keys():
            raise ValueError('review APK asset delta '+str(assets^hashes.keys()))
        for rel,path in files.items():
            if z.read('assets/'+rel)!=path.read_bytes():
                raise ValueError('APK mismatch '+rel)
    return dict(apk=sha(apk.read_bytes()),ndk=version,assets=hashes)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--apk',type=Path)
    args=parser.parse_args()
    expected=bundle()
    if args.write:
        NOTICE.parent.mkdir(exist_ok=True)
        NOTICE.write_text(expected,encoding='utf8',newline='\n')
    if NOTICE.read_text('utf8')!=expected:
        raise SystemExit('native notices changed, review CMake inputs')
    print('native notices match 5 dependencies including embedded jsmn')
    if args.apk:
        result=check_apk(args.apk)
        Path('out/apk-notices.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
        print('APK assets verified (files and decoded patches)',len(result['assets']))
