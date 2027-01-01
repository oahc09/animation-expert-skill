import unittest
import numpy as np
from tools.planar_binding import Mesh
from tools.planar_deform import safeguard,surface
from tools.swept_faces import swept


class SweptFacesTests(unittest.TestCase):
    def scene(self,width=.16,offset=4):
        a=np.array([[0.,0],[width,0],[0,width]])
        return Mesh(np.r_[a,a+[offset,0]],np.array([[0,1,2],[3,4,5]]))

    def test_both_endpoints_valid_but_temporal_crossing(self):
        m=self.scene();p=m.points.copy();p[:3,0]+=11;p[3:,0]-=1
        self.assertFalse(surface(m,p)['overlapPairs'])
        hit=swept(m,p)['firstPositiveInterval']
        self.assertAlmostEqual(hit['from'],(4-.16)/12);self.assertEqual(hit['pair'],[0,1])
        v,guard=safeguard(m,p,[0,3])
        self.assertEqual(guard['step'],.25);self.assertAlmostEqual(guard['anchorResidualPx'],8.25)
        self.assertIsNone(swept(m,v)['firstPositiveInterval'])
        self.assertEqual(guard['rejectedPath']['pair'],[0,1])
        # Overlapping independent, explicitly authored semantic layers must be allowed.
        v,r=safeguard(m,p,[0,3],face_layers=[2,7]);self.assertEqual(r['status'],'EXACT')
        s=m.points.copy();s[3:]-=[4,0]
        self.assertTrue(surface(m,s)['overlapPairs']);self.assertFalse(surface(m,s,face_layers=[2,7])['overlapPairs'])
        with self.assertRaises(ValueError):safeguard(m,p,[0,3],face_layers=[1])

    def test_short_contact_between_128_regular_samples_and_tangent(self):
        m=self.scene(width=.025,offset=5.013);p=m.points.copy();p[:3,0]+=160
        self.assertFalse(any(surface(m,m.points+(p-m.points)*t)['overlapPairs'] for t in np.linspace(0,1,128)))
        h=swept(m,p)['firstPositiveInterval'];self.assertAlmostEqual(h['from'],(5.013-.025)/160)
        m=self.scene();m.points[3:,1]+=.16;p=m.points.copy();p[:3,0]+=11
        self.assertIsNone(swept(m,p)['firstPositiveInterval'])
