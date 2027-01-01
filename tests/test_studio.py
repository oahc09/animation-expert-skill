import unittest
from tools.gait import measure,track
from tools.studio import expression


class StudioTest(unittest.TestCase):
    def test_lids(self):
        rows=[dict(eye=i==3) for i in range(8)]
        values=[expression(rows,i,dict(phase=-30))['lid'] for i in range(8)]
        self.assertEqual(values,[0,.24,.72,1,.77,.42,.13,0])

    def test_gait_and_injected_slip(self):
        rows=[dict(atUs=str(round(i*1e6/30)),events=['run'] if i==60 else []) for i in range(121)]
        poses=track(rows)
        for r in measure(poses):
            self.assertGreater(r['airborneFrames'],0)
            self.assertGreater(r['supportIntervals'],10)
            self.assertLess(max(r['slipM'],r['penetrationM'],r['lengthErrorM']),1e-6)
        poses[2]['rigs'][0]['legs'][0]['foot'][2]+=.01
        self.assertAlmostEqual(measure(poses)[0]['slipM'],.01)
