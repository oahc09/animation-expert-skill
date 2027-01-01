"""Audit metadata and optionally independently download pinned text. Never loads upstream code."""
import argparse, hashlib, json, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from urllib.request import urlopen
from tools.capability_advisor import ROOT


def audit(index,online=False):
    rows=index['observations'];seen=set()
    def one(r):
        if not re.fullmatch(r'[\w.-]+/[\w.-]+',r['repo']) or any(v in ('','.','..') for v in r['path'].split('/')):
            raise ValueError('invalid source location')
        if not re.fullmatch('[0-9a-f]{40}',r['commit']) or not re.fullmatch('[0-9a-f]{40}',r['blob']) or not r['blob'].startswith(r['expectedPrefix']):
            raise ValueError('invalid pinned blob')
        n=r['sourceLineCount'];lo,hi=r['lines']
        if not 1<=lo<=n or lo>hi or [lo,min(hi,n)]!=r['verifiedRange']:raise ValueError('invalid effective range: '+r['id'])
        state='BLOB_MATCH_SOURCE_RANGE_CLIPPED' if hi>n else 'MATCH'
        if r['result']!=state:raise ValueError('original source boundary not preserved')
        if online:
            url='https://raw.githubusercontent.com/'+r['repo']+'/'+r['commit']+'/'+quote(r['path'])
            with urlopen(url,timeout=30) as resp:raw=resp.read(8*1024*1024+1)
            if len(raw)>8*1024*1024:raise ValueError('source exceeds cap')
            blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            if blob!=r['blob'] or n!=len(raw.splitlines()):raise ValueError('pinned bytes or line count changed: '+r['id'])
        return state
    if len(rows)!=91 or len({r['id'] for r in rows})!=91:raise ValueError('missing or duplicate source')
    with ThreadPoolExecutor(5) as workers:states=list(workers.map(one,rows))
    return {'check':'online raw bytes' if online else 'manifest consistency','observations':len(states),
            'originalRangesMatched':states.count('MATCH'),'originalEndBeyondEOF':states.count('BLOB_MATCH_SOURCE_RANGE_CLIPPED')}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--online',action='store_true');a=p.parse_args()
    print(json.dumps(audit(json.loads((ROOT/'sources/v101-study-index.json').read_bytes()),a.online),indent=2))
