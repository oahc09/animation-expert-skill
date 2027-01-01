import struct, tempfile, unittest
from pathlib import Path
import numpy as np
from tools.volumetric_binding import voxel_graph,graph_weights,mesh_fields,segment_distances,pack
from tools.planar_binding import raster_mesh
from tools.volume_case import run

class VolumeBindingTests(unittest.TestCase):
    def test_metric_3d_axis_and_diagonal_disconnection(self):
        mask=np.ones((2,2,2),bool);coords,g=voxel_graph(mask,[1,2,4])
        # Along z, Euclidean x/y projection would assign the same value to distinct layers.
        w=graph_weights(g,[[0],[7]])
        z=np.flatnonzero((coords==[0,0,1]).all(1))[0]
        self.assertAlmostEqual(w[z,0],(1/4**2)/(1/4**2+1/3**2))
        mask=np.zeros((2,2,2),bool);mask[0,0,0]=mask[1,1,1]=mask[1,0,1]=True
        _,g=voxel_graph(mask,[1,1,1])
        with self.assertRaisesRegex(ValueError,'component'):graph_weights(g,[[1],[2]])
        with self.assertRaisesRegex(ValueError,'conflicting'):graph_weights(g,[[1],[1]])
    def test_segment_projection_and_degenerate_handle(self):
        d=segment_distances([[1,0,1],[4,0,0]],[[[0,0,0],[2,0,0]],[[0,0,0],[0,0,0]]])
        np.testing.assert_allclose(d,[[1,2**.5],[2,4]],atol=1e-12)
    def test_bbw_more_than_two_handles_not_complement_trick(self):
        m=raster_mesh(np.ones((3,4),bool));groups=[[0],[4],[8],[12],[16]]
        for method in ['graph','heat','bbw']:
            f=mesh_fields(m,groups,method)
            self.assertEqual(f.shape,(20,5));self.assertTrue(np.all(f>=0))
            np.testing.assert_allclose(f[[g[0] for g in groups]],np.eye(5),atol=1e-10)
            np.testing.assert_allclose(f.sum(1),1,atol=1e-10)
        with self.assertRaises(ValueError):mesh_fields(m,[[0],[0]],'bbw')
    def test_truncation_error_identity_and_integer_budget(self):
        w=np.array([[.5,.3,.15,.05]]);idx,q,_,drop=pack(w,2)
        self.assertEqual(q.sum(1).tolist(),[255]);self.assertAlmostEqual(drop[0],.2)
        x=np.array([4,1,-3,12]);keep=w[0,:2]@x[:2]/.8;discard=w[0,2:]@x[2:]/.2
        self.assertAlmostEqual(keep-w[0]@x,drop[0]*(keep-discard))
        a,b,_,_=pack([[.25,.25,.25,.25]],2);self.assertEqual(a.tolist(),[[0,1]]);self.assertEqual(b.tolist(),[[128,127]])
        with self.assertRaises(ValueError):pack([[0,0]],2)
    def test_original_volume_saved_outputs_are_decodable(self):
        with tempfile.TemporaryDirectory() as tmp:
            o=Path(tmp);result=run(o);b=(o/'weights.bin').read_bytes()
            self.assertEqual(b[:4],b'AWGT');version,count,width=struct.unpack_from('<III',b,4)
            self.assertEqual((version,count,width),(1,2600,8))
            t=np.frombuffer(b[16:],np.uint8).reshape(count,width,2);self.assertTrue(np.all(t[:,:,1].sum(1)==255));self.assertLess(t[:,:,0].max(),8)
            for row in result['rows']:
                v,s=row['metrics']['voxel'],row['metrics']['segment'];self.assertLess(v['oppositeLimbMeanLowerLeft'],s['oppositeLimbMeanLowerLeft'])
                for p in v['pose']+s['pose']:self.assertLess(p['maxRestError'],1e-12)
                self.assertGreater(v['pose'][0]['p95PosError'],v['pose'][2]['p95PosError'])
