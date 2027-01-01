"""Verify the v1.0.1 runtime study without executing any upstream source."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = set(["EsotericSoftware/spine-runtimes","DragonBones/DragonBonesJS","Live2D/CubismNativeFramework","Inochi2D/inochi2d","rive-app/rive-runtime","godotengine/godot","cocos/cocos-engine","needle-mirror/com.unity.2d.animation","pixijs-userland/spine","kestrelm/Creature_WebGL"])
FIXTURES = set(["fixtures/import/dragonbones-ear.json","fixtures/import/dragonbones-ear.dbbin","fixtures/import/dragonbones-setup.json","fixtures/import/spine42-setup.json","fixtures/diagnosis/scarf-owner.json","fixtures/binding/lamb.json"])


def load_lock():
    return json.loads((ROOT/'sources/runtime-v101-lock.json').read_text('utf8'))


def load_fixtures():
    return json.loads((ROOT/'sources/v101-fixtures.json').read_text('utf8'))


def check_fixtures(entries, root):
    if not isinstance(entries, dict) or set(entries) != FIXTURES:
        return ['unexpected fixture inventory']
    faults = []
    for name, expected in entries.items():
        path = root/name
        if not path.is_file():
            faults.append('missing ' + name)
        else:
            raw=path.read_bytes()
            if path.suffix=='.json':raw=raw.replace(b'\r\n',b'\n')
            if hashlib.sha256(raw).hexdigest()!=expected:faults.append('changed '+name)
    return faults


def validate(doc):
    if doc.get('schema') != 1 or doc.get('scope') != 'research-only':
        raise ValueError('unsupported source lock')
    sources, licenses = doc.get('sources',[]), doc.get('licenses',[])
    if [r.get('id') for r in sources] != [f'R{i:02}' for i in range(1,72)]:
        raise ValueError('expected exactly R01 through R71 in order')
    if {r.get('repo') for r in sources} != PROJECTS:
        raise ValueError('unexpected project inventory')
    for row in [*sources,*licenses]:
        path = row.get('path','')
        if (row.get('repo') not in PROJECTS or not re.fullmatch('[a-f0-9]{40}',row.get('commit',''))
                or not re.fullmatch('[a-f0-9]{40}',row.get('blob','')) or not row.get('ref')
                or not path or path.startswith('/') or any(v in ('','.','..') for v in path.split('/'))
                or any(ch in path for ch in ('\\','\n','\r','?','#'))):
            raise ValueError('unsafe or incomplete immutable path')
    for r in sources:
        line = r.get('lines')
        if (not isinstance(line,list) or len(line)!=2 or not all(type(n) is int for n in line)
                or not 1 <= line[0] <= line[1] or not r.get('topic')
                or not re.fullmatch('[a-f0-9]{12}',r.get('expectedPrefix',''))
                or not r['blob'].startswith(r['expectedPrefix'])):
            raise ValueError('invalid source evidence: '+r['id'])
    key=lambda r:(r['repo'],r['ref'],r['commit'])
    if (len(licenses)!=11 or len({key(r) for r in licenses})!=len(licenses)
            or {key(r) for r in sources}!={key(r) for r in licenses}
            or any(not r.get('label') or r.get('scope')!='research-only' for r in licenses)):
        raise ValueError('each revision needs its own license witness')


def download(repo,commit,path):
    url=f'https://raw.githubusercontent.com/{repo}/{commit}/'+quote(path,safe='/')
    with urlopen(url,timeout=18) as response:
        return response.read()


def audit(doc,fetch=None):
    validate(doc)
    rows=doc['sources']+doc['licenses']
    if fetch is None:
        return {'mode':'offline-structure','status':'STRUCTURE_OK','locations':len(doc['sources']),
                'licenseRevisions':len(doc['licenses']),'networkVerified':False}
    keys=sorted({(r['repo'],r['commit'],r['path']) for r in rows})
    def get(key):
        try:
            raw=fetch(*key)
            blob=hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
            return key,(blob,len(raw.splitlines()),None)
        except (OSError,URLError) as exc:
            return key,(None,None,str(exc))
    with ThreadPoolExecutor(max_workers=5) as pool:
        results=dict(pool.map(get,keys))
    checked=[]
    for r in rows:
        blob,n,error=results[r['repo'],r['commit'],r['path']]
        status=('BLOCKED' if error is not None else 'DRIFT' if blob!=r['blob'] else
                'RANGE_ERROR' if 'lines' in r and n<r['lines'][1] else 'MATCH')
        checked.append({'id':r.get('id','LICENSE:'+r['repo']+':'+r['ref']),'status':status,
                        'actualBlob':blob,'error':error})
    states={x['status'] for x in checked}
    return {'mode':'immutable-bytes','status':'FAIL' if states&{'DRIFT','RANGE_ERROR'} else
            'BLOCKED' if 'BLOCKED' in states else 'PASS','networkVerified':states=={'MATCH'},
            'uniqueFiles':len(keys),'results':checked}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--online',action='store_true')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    report=audit(load_lock(),download if args.online else None)
    faults=check_fixtures(load_fixtures(),ROOT)
    report['fixtureIssues']=faults
    if faults:
        report['status']='FAIL'
    data=json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(data,'utf8')
    print(report['status'],f"networkVerified={report['networkVerified']}",'fixtureIssues=',faults)
    return {'FAIL':1,'BLOCKED':2}.get(report['status'],0)


if __name__=='__main__':
    raise SystemExit(main())
