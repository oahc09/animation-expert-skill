"""Full native per-pass transport uses actual payload bytes, not instance IDs as geometry."""
import json,struct,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def run_case(where,n,stagger,bake,corrupt=False):
 root=Path(where);rows=[struct.pack('<4f',i,i*i,.25,-i) for i in range(65)]
 req=dict(count=n,stagger=stagger,baked=bake,frameCount=65,rowBytes=16)
 for name,data in [('r',json.dumps(req).encode()),('v',b''.join(rows)[:-1] if corrupt else b''.join(rows))]:(root/name).write_bytes(data)
 exe=ROOT/'out/cpu/full_pose_transport'
 proc=subprocess.run([str(exe),*(str(root/f) for f in ['r','v','p','d'])],capture_output=True)
 if corrupt:return proc.returncode,proc.stderr
 if proc.returncode:raise AssertionError(proc.stderr)
 d=json.loads((root/'d').read_text());packet=(root/'p').read_bytes()
 for i,(old,new) in enumerate(d['instancePairs']):
  at=1+i if stagger else 19
  for slot,t in [(old,at-1),(new,at)]:
   if packet[16*slot:16*(slot+1)]!=rows[t]:raise AssertionError('wrong frame or stale bytes')
 return d
class NativeFullPoseTransport(unittest.TestCase):
 def test_stagger_sync_and_bypass(self):
  with tempfile.TemporaryDirectory() as temp:
   for n in [1,16,64]:
    for s in [False,True]:
     for b in [False,True]:
      q=run_case(temp,n,s,b);miss=n+1 if s else 2
      self.assertEqual((q['hits'],q['misses'],q['bypassOracleReads'],q['payloadPeak']),(8*n-miss,miss,8*n,16*miss))
      self.assertEqual(q['layer'],'geometry' if b else 'palette')
 def test_incomplete_source_is_not_a_valid_bake(self):
  with tempfile.TemporaryDirectory() as temp:
   status,msg=run_case(temp,16,True,True,True);self.assertNotEqual(status,0);self.assertIn(b'length mismatch',msg);self.assertFalse((Path(temp)/'p').exists())
