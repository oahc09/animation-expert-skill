"""Explicit refresh of GitHub references pinned in the development plan."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.request
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'sources/lock.json'


def entries():
    plan = next((ROOT / 'docs').glob('*Development_Plan*.md')).read_text('utf8')
    pattern = r'- \*\*(S\d+)\*\* \[.*?\]\(https://github.com/([^/]+/[^/]+)/blob/([^/]+)/([^#]+)#([^)]+)\).*?blob .(\w{40}).*?\n  (.+)'
    for match in re.finditer(pattern, plan):
        yield dict(zip(('id','repo','ref','path','lines','expected','note'), match.groups()))


def resolve(key):
    repo, ref = key
    try:
        result = subprocess.check_output(['git','ls-remote','https://github.com/'+repo+'.git',
            'refs/heads/'+ref,'refs/tags/'+ref,'refs/tags/'+ref+'^{}'], timeout=45, text=True)
        return result.splitlines()[-1].split()[0]
    except (IndexError, subprocess.SubprocessError, OSError):
        return None


@lru_cache(maxsize=32)
def fetch(url):
    with urllib.request.urlopen(url, timeout=25) as response:
        return response.read()


def inspect(item):
    item = dict(item)
    item['status'] = 'BLOCKED'
    if item.get('commit'):
        url = 'https://raw.githubusercontent.com/{repo}/{commit}/{path}'.format(**item)
        try:
            data = fetch(url)
            item['blob'] = hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
            valid=(item['blob']==item['expected'] and item.get('scope')=='research-only'
                   and item.get('symbol') and item['symbol'].encode() in data and item.get('license')
                   and item.get('licensePath'))
            if valid:
                source='https://raw.githubusercontent.com/{repo}/{commit}/{licensePath}'.format(**item)
                valid=hashlib.sha256(fetch(source)).hexdigest()==item.get('licenseSha256')
            item['status'] = 'MATCH' if valid else 'REVIEW'
        except OSError as error:
            print(item['id'], error)
    return item


if __name__ == '__main__':
    items = list(entries())
    assert len(items)==24
    previous={row['id']:row for row in json.loads(LOCK.read_text('utf8'))} if LOCK.exists() else {}
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        keys = sorted(set((i['repo'],i['ref']) for i in items))
        pins = dict(zip(keys,pool.map(resolve,keys)))
        for i in items:
            i['commit'] = pins[i['repo'],i['ref']]
            prior=previous.get(i['id'],{})
            if all(prior.get(k)==i[k] for k in ('repo','path','expected')):
                for k in ('symbol','scope','license','licensePath','licenseSha256','fileLicense','fileLicenseLines'):
                    if k in prior:
                        i[k]=prior[k]
        results = list(pool.map(inspect, items))
    LOCK.parent.mkdir(exist_ok=True)
    failed=any(i['status']!='MATCH' for i in results)
    target=ROOT/'out/source-review.json' if failed else LOCK
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n','utf8')
    for i in results:
        print(i['id'],i['status'])
    raise SystemExit(3 if failed else 0)
