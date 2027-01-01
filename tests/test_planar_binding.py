import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from tools.layered_binding import audit, prepare, skeleton
from tools.planar_binding import Mesh, oriented, raster_mesh

ROOT=Path(__file__).resolve().parents[1]

class BindingTests(unittest.TestCase):
    def test_single_triangle_fem(self):
        m=Mesh([[0,0],[2,0],[0,2]],[[0,1,2]])
        np.testing.assert_allclose(m.mass,[2/3]*3)
        np.testing.assert_allclose(m.L.toarray(),[[1,-.5,-.5],[-.5,.5,0],[-.5,0,.5]])
        np.testing.assert_allclose(oriented(m.points,m.faces),[4])

    def test_symmetric_strip_and_hard_handles(self):
        mesh=raster_mesh([[1,1,1,1]])
        x=mesh.points[:,0]
        for name in ('euclidean','graph','heat','bbw'):
            w=mesh.weights(np.where(x==0)[0],np.where(x==4)[0],name)
            self.assertTrue(np.all((0<=w)&(w<=1)),name)
            np.testing.assert_allclose(w[x==0],1.)
            np.testing.assert_allclose(w[x==4],0.)
            # All four methods are symmetric under a half-turn, including diagonal-edge graph.
            for k,(a,b) in enumerate(mesh.points):
                mirror=np.flatnonzero(np.all(mesh.points==[4-a,1-b],axis=1))[0]
                self.assertAlmostEqual(float(w[k]+w[mirror]),1.,places=6,msg=name)
        posed=mesh.pose(w,np.array([0,0]),0)
        np.testing.assert_allclose(posed,mesh.points)

    def test_unsupported_components_and_degenerate_triangle(self):
        with self.assertRaisesRegex(ValueError,'degenerate'):Mesh([[0,0],[0,1],[1,0]],[[0,1,2]])
        m=raster_mesh([[1,0,1,0,1]])
        for name in ('graph','heat','bbw'):
            with self.assertRaisesRegex(ValueError,'component'):m.weights([0],[4],name)
            with self.assertRaisesRegex(ValueError,'conflicting'):m.weights([0],[0],name)
        for method in ('graph','heat','bbw'):
            s=m.weights([0,4],[8],method)
            np.testing.assert_allclose(s[:8],1,atol=1e-6);np.testing.assert_allclose(s[8:],0,atol=1e-6)

    def test_arap_rigid_equivariance_and_fold_detection(self):
        m=raster_mesh(np.ones((3,3)))
        rotated=m.points@[[0,1],[-1,0]]+[5.,-2.]
        np.testing.assert_allclose(m.arap(rotated,[0,1],10),rotated,atol=1e-8)
        q=rotated.copy();q[:,0]*=-1
        self.assertEqual(m.metrics(q,[0,2])['nonpositiveFaces'],len(m.faces))

    def test_masks_and_ambiguous_layer(self):
        self.assertEqual(audit(np.array([[1,1,1],[1,0,1],[1,1,1]],dtype=bool))['holes4'],1)
        self.assertEqual(audit(np.array([[1,0,1]],dtype=bool))['components8'],2)
        doc={'grid':['aaab'],'layers':{'a':{'id':'base','parent':None},'b':{'id':'tail','parent':'base'}}}
        tags,_=prepare(doc)
        with self.assertRaisesRegex(ValueError,'ambiguous'):skeleton(doc,tags)
        doc['layers']['a']['parent']='tail'
        with self.assertRaises(ValueError):prepare(doc)

    def test_public_commands_and_numeric_bake(self):
        with tempfile.TemporaryDirectory() as d:
            for cmd in ('inspect-mask','propose-rig','solve-weights','deform-sweep','bake-correctives'):
                out=Path(d)/(cmd+'.json')
                subprocess.run([sys.executable,'animctl',cmd,'--case','lamb','--out',str(out)],cwd=ROOT,check=True)
                data=json.loads(out.read_bytes())
                if cmd=='inspect-mask':
                    self.assertEqual(data['mask']['pixels'],108)
                    self.assertEqual(data['mask']['components8'],1)
                if cmd=='propose-rig':
                    self.assertEqual({b['parent'] for b in data['bones']},{None,'body','head'})
                if cmd=='solve-weights':
                    self.assertEqual(len(data['vertices']),148);self.assertEqual(len(data['faces']),216)
                    self.assertEqual(set(data['movingWeights']),{'graph','heat','bbw'})
                if cmd=='bake-correctives':
                    for sample in data['samples']:
                        if sample['method']=='bbw+arap':
                            self.assertEqual(sample['bakeStatus'],'CANDIDATE')
                            self.assertEqual(len(sample['postSkinOffsets']),148)
                if cmd=='deform-sweep':
                    row={r['method']:r for r in data['samples'] if r['deg']==80}
                    self.assertLess(row['bbw']['fixedRegionMeanPx'],row['graph']['fixedRegionMeanPx'])
                    self.assertLess(row['bbw+arap']['edgeStrainP95'],row['bbw']['edgeStrainP95'])
                    self.assertGreater(row['bbw+arap']['fixedRegionMeanPx'],row['bbw']['fixedRegionMeanPx'])
                    self.assertEqual(row['bbw+arap']['nonpositiveFaces'],0)
