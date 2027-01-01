import unittest
from tools.db_path_profile import SourceOpenPath

class SourcePathTests(unittest.TestCase):
    def setUp(self):
        self.v=dict(type='path',vertices=[-1,0, 0,0, 2,0, 4,0, 6,0, 8,0, 10,0, 12,0, 13,0],lengths=[9,12])
    def test_source_lengths_and_constant_mode_are_distinct(self):
        self.assertEqual(SourceOpenPath(self.v).sample(.75),(6,0))
        for f in [0,.25,.75,1]:
            x,y=SourceOpenPath({**self.v,'constantSpeed':True}).sample(f);self.assertAlmostEqual(x,12*f);self.assertEqual(y,0)
    def test_world_space_is_explicit(self):
        self.assertEqual(SourceOpenPath(self.v,parent=(0,-2,1,0,5,8)).sample(.75),(5,-4))
        with self.assertRaisesRegex(ValueError,'resolved'):SourceOpenPath({**self.v,'weights':[1]})
        with self.assertRaisesRegex(ValueError,'incomplete'):SourceOpenPath(self.v,resolved=[[0,0]])
        for bad in ([6,6],[4],[7,float('nan')]):
            with self.assertRaises(ValueError):SourceOpenPath({**self.v,'lengths':bad})
        for f in [-.1,1.5,float('nan')]:
            with self.assertRaises(ValueError):SourceOpenPath(self.v).sample(f)
        with self.assertRaisesRegex(ValueError,'open'):SourceOpenPath({**self.v,'closed':True})
