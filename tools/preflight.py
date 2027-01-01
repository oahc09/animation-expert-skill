"""Offline checks for pinned resources and build prerequisites."""
from hashlib import sha256
from importlib.metadata import version,PackageNotFoundError
import json
import os
from pathlib import Path
import shutil


def assets():
    expected=json.loads(Path('sources/assets.json').read_text('utf8'))
    missing=[]
    changed=[]
    for name,digest in expected.items():
        file=Path(name)
        if not file.is_file():
            missing.append(name)
            continue
        raw=file.read_bytes()
        if file.suffix not in ('.png','.webp','.jar'):
            raw=raw.replace(b'\r\n',b'\n')
        if sha256(raw).hexdigest()!=digest:
            changed.append(name)
    print('assets',len(expected)-len(missing)-len(changed),'matched','missing',missing,'changed',changed)
    return 1 if changed else 2 if missing else 0


def toolchain():
    missing=[name for name in ('cmake','ctest','java','node','npm','adb') if not shutil.which(name)]
    sdk=Path(os.getenv('ANDROID_HOME') or os.getenv('ANDROID_SDK_ROOT') or 'missing-android-sdk')
    for path in ('ndk/29.0.14206865','platforms/android-35/android.jar','cmake/3.31.1/bin'):
        if not (sdk/path).exists():
            missing.append(path)
    for dep in Path('requirements.txt').read_text('utf8').splitlines():
        if not dep.strip() or dep.startswith('#'):
            continue
        name,wanted=dep.split('==')
        try:
            if version(name)!=wanted:
                missing.append(dep)
        except PackageNotFoundError:
            missing.append(dep)
    print('toolchain prerequisites',missing or 'present')
    return 2 if missing else 0
