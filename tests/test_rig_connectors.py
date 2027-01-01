import unittest
import numpy as np
from tools.mesh_rig import fit
from tools.rig_connectors import parts,refine,nearest_surface


def cuboid(x,y,z,dx,dy,dz):
    pts=np.array([[x+i*dx,y+j*dy,z+k*dz] for i in range(2) for j in range(2) for k in range(2)])
    return pts[[[0,1,3],[0,3,2],[4,6,7],[4,7,5],[0,4,5],[0,5,1],[2,3,7],[2,7,6],[0,2,6],[0,6,4],[1,5,7],[1,7,3]]]


def rig(tri,pin=None):
    template=[dict(id='chest',parent=None,normalized=[.5,.3,.5]),dict(id='neck',parent='chest',normalized=[.5,.58,.5]),dict(id='head',parent='neck',normalized=[.5,.80,.5])]
    return fit(tri,template,24,pin)


class GeometricConnectorTests(unittest.TestCase):
    def shape(self):
        return (cuboid(-.6,0,-.5,1.2,1.15,1.),cuboid(-.65,1.25,-.52,1.3,.75,1.04),cuboid(-.075,1.10,-.06,.15,.24,.12))

    def test_one_connector_and_deep_copies(self):
        a,b,c=self.shape();t=np.r_[a,b,c];base=rig(t);new,why=refine(t,base)
        self.assertEqual(why['status'],'REFINED');self.assertEqual(why['edited'],['neck','head'])
        self.assertEqual(base['nodes'][2].get('landmarkMethod'),None)
        self.assertAlmostEqual(new['nodes'][1]['world'][1],1.125)
        for n in new['nodes'][1:]:
            parent=next(x for x in new['nodes'] if x['id']==n['parent'])
            np.testing.assert_allclose(np.array(parent['world'])+n['localRestTranslation'],n['world'])

    def test_no_connector_ambiguous_or_locked_abstains(self):
        a,b,c=self.shape();t=np.r_[a,b,c];r=rig(t)
        for tri in [np.r_[a,b],np.r_[a,b,c+[-.077,0,0],c+[.077,0,0]]]:
            new,why=refine(tri,r);self.assertEqual(why['status'],'UNSUPPORTED');self.assertEqual(new,r)
        rr=rig(t,{'neck':[0,1.12,0]});new,why=refine(t,rr)
        self.assertIn('lock',why['reason']);self.assertEqual(new,rr)

    def test_surface_not_vertex_distance(self):
        wall=np.array([[[0.,0,0],[10,0,0],[0,10,0]]])
        np.testing.assert_allclose(nearest_surface([[2,2,1],[6,6,0],[-1,0,0]],wall),[1,np.sqrt(2),1],atol=1e-12)
