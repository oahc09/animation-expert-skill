import json,unittest
from pathlib import Path
from tools.db_mesh_ffd import sample
from tools.mesh_quality2d import winding
FIX=Path('fixtures/ffd/dragonbones-cheek.json')
class MeshFFDTests(unittest.TestCase):
    def setUp(self):self.d=json.loads(FIX.read_bytes())
    def get(self,t):return sample(self.d,'switch',t,'face')
    def test_odd_scalar_offset_and_changed_owner(self):
        a=self.get(0);self.assertEqual(a['sourceDeltas'],[[0,0],[0,3],[2,0],[0,0]])
        b=self.get(4);self.assertNotEqual(a['owner'],b['owner']);self.assertEqual(len(b['values']),6)
        self.assertAlmostEqual(b['values'][2][0],-.25);self.assertEqual(self.get(8)['values'],a['bind'])
    def test_translation_is_not_a_delta(self):
        before=self.get(4);r=self.d['armature'][0]['skin'][0]['slot'][0]['display'][1]
        r['slotPose'][4]+=100;r['bonePose'][5]-=24
        after=self.get(4);self.assertEqual(before['values'],after['values']);self.assertNotEqual(before['weights'],after['weights'])
    def test_wrong_topology_and_ease_fail(self):
        k=self.d['armature'][0]['animation'][0]['ffd'][0]['frame'][0]
        k['offset']=8
        with self.assertRaisesRegex(ValueError,'topology'):self.get(0)
        k['offset']=0;k['tweenEasing']=.5
        with self.assertRaisesRegex(ValueError,'linear or held'):self.get(0)
    def test_per_face_winding_handles_reflection_and_relative_scale(self):
        for s in (1e-8,-1,1e6):
            b=[[0,0],[s,0],[0,2]];tri=[0,1,2]
            self.assertEqual(winding(b,b,tri)[0]['status'],'OK')
            self.assertEqual(winding(b,[b[0],b[1],[0,-1]],tri)[0]['status'],'FLIPPED')
            self.assertEqual(winding(b,[b[0],b[1],[0,.01]],tri)[0]['status'],'NEAR_COLLAPSED')
        self.assertEqual(winding([[0,0],[1,0],[2,0]],[[0,0],[1,0],[0,2]],[0,1,2])[0]['status'],'UNDEFINED_REFERENCE')
