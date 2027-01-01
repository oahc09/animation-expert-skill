import json,unittest
from pathlib import Path
from tools.source_frame_events import EventTrack,parse_frames
from tools.rig_import import InputError
from tools.dragonbones_asset import decode
class SourceCallbacks(unittest.TestCase):
 def test_forward_reverse_boundaries(self):
    t=EventTrack(100,[dict(frame=20,name='a'),dict(frame=80,name='b')],0)
    self.assertEqual([i['at'] for i in t.events(10,250)['events']],[20,80,120,180,220])
    self.assertEqual([i['at'] for i in t.events(220,20)['events']],[180,120,80,20])
    for kw in [dict(silent=True),dict(reverse=False)]:self.assertEqual(t.events(220,20,**kw)['events'],[])
 def test_boundaries_repeats_clamp_and_budget(self):
    t=EventTrack(8,[dict(frame=0,name='a'),dict(frame=0,name='b'),dict(frame=3,name='c')],2)
    self.assertEqual(t.startup()['count'],2);self.assertEqual(t.events(0,0)['count'],0)
    self.assertEqual([e['name'] for e in t.events(0,100)['events']],['c','a','b','c'])
    self.assertEqual([e['name'] for e in t.events(8,0)['events']],['c','b','a'])
    self.assertEqual(t.events(0,8,policy='source-small-step')['status'],'SUBSTEP_REQUIRED')
    e=EventTrack(1,[dict(frame=0,name='x')],0).events(0,10**18,limit=3);self.assertEqual((e['status'],len(e['events']),e['count']),('TRUNCATED',3,10**18))
    self.assertEqual(EventTrack(8,[],1).events(2,8)['count'],0)
 def test_no_execution_or_silent_loss_of_unknown_fields(self):
    with self.assertRaisesRegex(InputError,'/0/action'):parse_frames([{'duration':8,'action':'goto'}],8,'/frame',[])
    with self.assertRaisesRegex(InputError,'/0/sound'):parse_frames([{'duration':8,'sound':'voice'}],8,'/frame',[])
    with self.assertRaises(InputError):parse_frames([{'duration':8,'event':''}],8,'/frame',[])
    with self.assertRaises(InputError):parse_frames([{'duration':2}],8,'/frame',[])
    doc=json.loads(Path('fixtures/rig/source-frame-callbacks.json').read_bytes())['document'];track=decode(json.dumps(doc).encode(),[])['clips']['pulse']
    self.assertEqual(track['events'],[dict(frame=k,name=n) for k,n in [(2,'pin'),(4,'spark'),(6,'settle')]])
 def test_finite_steps_against_brute_force(self):
    for loops in [0,1,2,3]:
     t=EventTrack(7,[dict(frame=k,name=str(k)) for k in [0,3,6]],loops)
     clamp=lambda k:max(0,k) if not loops else max(0,min(k,loops*7))
     for a in range(-2,30):
      for b in range(-2,30):
       x,y=clamp(a),clamp(b);seq=range(x+1,y+1) if x<=y else range(x-1,y-1,-1)
       exp=[i for i in seq if i%7 in {0,3,6} and(not loops or i<7*loops)]
       self.assertEqual([v['at'] for v in t.events(a,b)['events']],exp)
