import unittest
from tools.polish import motion


class PolishTest(unittest.TestCase):
    def test_contact_and_trigger(self):
        rows=[dict(atUs=str(round(i*1e6/30)),events=['touch'] if i==5 else [],wind=0)
              for i in range(50)]
        poses=list(motion(rows,1))
        self.assertEqual([(p['atUs'],p['events']) for p in poses],[(r['atUs'],r['events']) for r in rows])
        self.assertTrue(all(p['bend']==0 for p in poses[:6]))
        self.assertGreater(poses[9]['bend'],0)
        self.assertGreater(poses[31]['bend'],0)
        self.assertEqual(max(range(len(poses)),key=lambda i:poses[i]['lift']),20)
        for i,p in enumerate(poses):
            self.assertAlmostEqual(p['sx']*p['sy'],1)
            self.assertEqual(p['hoofY']<poses[0]['hoofY'],12<i<28)
