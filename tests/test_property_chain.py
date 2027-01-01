import unittest
from tools.property_chain import outgoing
def entry(n,k,age=0,duration=1,**kwargs):
 return dict(name=n,keys=k,age=age,duration=duration,alpha=1,interrupt=1,eventThreshold=.5,**kwargs)
class SourceMixOwnership(unittest.TestCase):
 def test_holdmix_follows_later_omission_not_immediate_blend(self):
  a=entry('A',['hand','body','foot']);b=entry('B',['hand','body'],.8);c=entry('C',['body'],.2)
  out=outgoing([a,b,c]);rows=out['outgoing']
  self.assertEqual([(r['mode'],r['releaseBy']) for r in rows],[('hold-mix','C'),('hold-first',None),('first',None),('subsequent',None),('subsequent',None)])
  for r,val in zip(rows,[.8,1,.2,.8,.8]):self.assertAlmostEqual(r['alpha'],val)
  self.assertEqual([q['eventsEligible'] for q in out['eventEligibility']],[False,True])
 def test_reverse_equality_and_zero_duration_do_not_repeat_events(self):
  a=entry('A',['x'],reverse=True);b=entry('B',[],.1,1,holdPrevious=True);self.assertFalse(outgoing([a,b])['eventEligibility'][0]['eventsEligible'])
  self.assertEqual(outgoing([a,b])['outgoing'][0]['mode'],'hold-first')
  del a['reverse'];b['age']=.5;self.assertFalse(outgoing([a,b])['eventEligibility'][0]['eventsEligible'])
  b['age']=0;b['duration']=0;self.assertEqual(outgoing([a,b])['eventEligibility'][0]['mix'],1)
 def test_initial_unmixed_entry_holds_until_replaced_and_weights_combine(self):
  a=entry('A',['x'],duration=0);a['alpha']=.8;b=entry('B',['x'],.9);b['interrupt']=.75;c=entry('C',[],.95)
  r=outgoing([a,b,c])['outgoing'][0];self.assertEqual(r['mode'],'hold-first');self.assertAlmostEqual(r['alpha'],.6)
