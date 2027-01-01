import unittest
from tools.gaze_gait import apply,measure_upper,stimulus
from tools.locomotion_case import simulate

class UpperLayerOwnership(unittest.TestCase):
    def test_rig_look_response_and_foot_ownership(self):
        src,_=simulate(4);look=apply(src,4);no_touch=apply(src,4,touch=False)
        m=measure_upper(look,no_touch)
        self.assertLess(m['eyeHalfTicks'],m['headHalfTicks'])
        self.assertGreater(m['leftEarTouchChange'],.15)
        self.assertEqual(m['rightEarTouchChange'],0.)
        for a,b,original in zip(look,apply(src,4,False),src):
            self.assertEqual(a['feet'],original['feet']);self.assertEqual(a['support'],b['support'])
        self.assertTrue(all(a['ears']==b['ears'] for a,b in zip(look[:500],no_touch[:500])))
