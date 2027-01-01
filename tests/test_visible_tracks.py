import unittest
import numpy as np
from tools.visible_tracks import VisibleTracks,fit_visible_layer
class VisibleTracksCases(unittest.TestCase):
    def test_uniform_and_full_mask(self):
        g=np.zeros((90,90,3),'uint8');anchor=[[32,32],[60,60]]
        with self.assertRaises(ValueError):VisibleTracks(g,anchor)
        textured=np.random.default_rng(0).integers(0,255,g.shape,dtype='uint8');m=VisibleTracks(textured,anchor)
        self.assertTrue(all(v['xy'] is None for v in m.update(g)))
    def test_mesh_does_not_emit_hidden_points(self):
        rest=np.array([[0,0],[5,0],[0,5],[5,5],[2,2]],float)
        rows=[dict(cameraStabilized=(v+[4,8]).tolist(),confidence=1) for v in rest];rows[2]={'xy':None}
        r=fit_visible_layer(rest,rows);self.assertEqual(r['status'],'OBSERVED');self.assertIsNone(r['keys'][2])
        for i in [0,1,3,4]:np.testing.assert_allclose(r['keys'][i],rest[i]+[4,8],atol=1e-8)
        self.assertEqual(fit_visible_layer(rest,[{'xy':None}]*5)['status'],'UNKNOWN')
    def test_isoluminant_occluder_and_exposure(self):
        from tools.visible_tracks import gray
        y=np.random.default_rng(1706).integers(30,71,(25,25),dtype=np.uint8)
        a=np.full((82,94,3),48,np.uint8);b=a.copy()
        for im,k,idx in [(a,.299,0),(b,.587,1)]:
            im[26:51,34:59]=0;im[26:51,34:59,idx]=np.rint(y/k).astype('uint8')
        np.testing.assert_array_equal(gray(a),gray(b))
        tr=VisibleTracks(a,[[46,38]])
        self.assertIsNone(tr.update(b)[0]['xy'])
        self.assertIsNone(tr.update(b)[0]['xy'])
        self.assertEqual(tr.update(a)[0]['source'],'reacquired')
        dim=np.rint(a*.80).astype('uint8')
        self.assertIsNotNone(tr.update(dim)[0]['xy'])
    def test_surface_truth_uses_intersection_not_centroid(self):
        from tools.visible_tracks_case import surface_ray
        tri=np.array([[[0,0],[6,0],[0,6]]]*2,float)
        z=np.array([[0,0,6],[3,3,3]],float)
        i,b,d=surface_ray(tri,z,[.2,5.2])
        self.assertEqual(i,0);self.assertAlmostEqual(d,5.2);self.assertAlmostEqual(b.sum(),1)
        self.assertEqual(surface_ray(tri,z,[.2,.2])[0],1)
        self.assertEqual(surface_ray(tri,z,[8,8]),(None,None,None))
