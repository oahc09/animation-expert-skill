import copy,unittest
from tools.observation_guide import rebuild,gltf,design_fill
def take():
    first=[[0.,0.],[8.,0.],[0.,8.],[9.,9.]]
    return dict(ids=['a','b','c','d'],groups=['body']*4,frames=[dict(timeUs=t,cameraOffset=[i,0],points=([None]*4 if i==2 else [[x+i,y+i] for x,y in first])) for i,t in enumerate([120000,145125,202233,240123,292001])])
class Guide(unittest.TestCase):
    def test_preserve_locks_and_missing_when_fitting_then_visible_only_fill(self):
        d=take();g=rebuild(d);self.assertEqual(g['frames'][0]['xy'],d['frames'][0]['points']);self.assertEqual(g['frames'][2]['xy'],[None]*4)
        self.assertEqual(g['frames'][-1]['xy'],[[p[0]-4,p[1]] for p in d['frames'][-1]['points']])
        alt=design_fill(g,[dict(id='a',fromUs=145125,toUs=240123)])
        self.assertEqual(g['frames'][2]['xy'],[None]*4);self.assertEqual(alt['frames'][2]['generatedIds'],['a'])
        self.assertEqual(gltf(alt)['extras']['generatedIdsByFrame'],[[],[],['a'],[],[]]);self.assertEqual(alt['frames'][2]['xy'][1:],[None]*3)
    def test_known_updates_never_overwrite_locked_end_or_existing_art(self):
        d=take();g=rebuild(d,[dict(timeUs=145125,id='c',xy=[20.,21.])]);self.assertEqual(g['frames'][1]['xy'][2],[19.,21.])
        with self.assertRaises(ValueError):design_fill(g,[dict(id='a',fromUs=120000,toUs=292001)])
        with self.assertRaises(ValueError):rebuild(d,[dict(timeUs=120000,id='a',xy=[.1,0])])
        d['frames'][0]['cameraOffset']=None
        with self.assertRaises(ValueError):rebuild(d)
    def test_float32_time_alias_reject(self):
        g=dict(ids=['a'],groups=['b'],frames=[{'timeUs':t,'xy':[[1,2]]} for t in [0,2**48,2**48+1]])
        with self.assertRaises(ValueError):gltf(g)
