import unittest
from dataclasses import replace
import numpy as np
from scipy.spatial.transform import Rotation
from tools.skin3d import choose_path,dq_rigid,encode,encode_local,full,full_local,palette,scalar

class Skin3dTests(unittest.TestCase):
    def setUp(self):
        self.p=[[1.,0,0],[0,1,0]];self.w=[[1,1],[1,1]]
        self.m=np.repeat(np.eye(4)[None],2,axis=0);self.ib=self.m.copy();self.root=np.eye(4)
        self.m[0,0,3]=2;self.m[1,1,3]=2

    def test_float_and_u8_anchors(self):
        np.testing.assert_allclose(full(self.p,self.w,self.m,self.ib,self.root)[0],[2,1,0])
        for k in (2,4,8):
            for local in (True,False):
                s=encode(self.p,self.w,self.ib,k,local)
                np.testing.assert_allclose(scalar(s,palette(s,self.m,self.ib,self.root))[0],[1+256/255,254/255,0],atol=2e-7)

    def test_distinct_inverse_root_and_reordered_palette(self):
        self.w=[[1,3],[3,1]];self.ib[:,1,3]=[-.5,1];self.root[:3,:3]=np.diag([2,.5,-3]);self.root[:3,3]=[8,10,-4]
        out=[]
        for perm in ([0,1],[1,0]):
            w=np.asarray(self.w)[:,perm];m=self.m[perm];ib=self.ib[perm]
            for local in (True,False):
                s=encode(self.p,w,ib,4,local);out.append(scalar(s,palette(s,m,ib,self.root)))
        for v in out:np.testing.assert_allclose(v,out[0],atol=2e-6)
        with self.assertRaises(ValueError):palette(s,m,ib,np.zeros((4,4)))

    def test_invalid_ranges_masses_and_nonfinite(self):
        with self.assertRaises(ValueError):encode(self.p,[[0,0],[1,0]],self.ib,4,False)
        for local in (True,False):
            s=encode(self.p,self.w,self.ib,4,local)
            with self.assertRaises(ValueError):replace(s,indices=s.indices+9).validate(2)
            with self.assertRaises(ValueError):replace(s,weights=np.zeros_like(s.weights)).validate(2)

    def test_dq_hemisphere_unit_and_nonrigid_fallback(self):
        self.m[:,:3,:3]=Rotation.from_euler('z',[[179],[-179]],degrees=True).as_matrix()
        self.m[:,:3,3]=[1,2,3]
        want=np.array([[0,2,3],[1,1,3]])
        np.testing.assert_allclose(dq_rigid(self.p,self.w,self.m),want,atol=1e-8)
        np.testing.assert_allclose(dq_rigid(self.p,self.w,self.m,[-1,1]),want,atol=1e-8)
        for a in (np.diag([1,1,-1,1]),np.diag([2,.5,1,1])):
            with self.assertRaises(ValueError):dq_rigid(self.p,self.w,a@self.m)

    def test_affine_per_influence_author_offsets_and_error_budget(self):
        pts=np.array([[[1,0,0],[1,.5,.25]],[[0,1,.5],[1,1,0]]])
        np.testing.assert_allclose(full_local(pts,self.w,self.m,self.root)[0],[2,1.25,.125])
        s=encode_local(pts,self.w,2)
        np.testing.assert_allclose(scalar(s,self.m)[0],[1+256/255,2.5*127/255,.25*127/255],atol=2e-7)
        scores={2:.2,4:.09,8:.01}
        self.assertEqual([choose_path(scores,t) for t in [.2,.1,.02,0]],['GLES_2','GLES_4','GLES_8','CPU_FULL'])
        with self.assertRaises(ValueError):choose_path({2:.02,4:.01},.005)
