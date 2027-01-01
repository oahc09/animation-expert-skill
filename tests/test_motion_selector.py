import unittest
import numpy as np
from tools import learned_infill as ai
from tools.infill_selection import select
from tools.support_contacts import infer

class MotionSelectorTests(unittest.TestCase):
    def test_boundary_matches_direction_through_rotation_wrap_and_keeps_all_locks(self):
        from scipy.spatial.transform import Rotation
        from tools.infill_boundary import match,max_boundary_jump
        deg=np.array([142,152,162,172,-135,-60,84,-170,80,-129,-119,-109,-99])
        q=Rotation.from_euler('y',deg[:,None],degrees=True).as_quat()[:,None,:];mask=np.ones((13,1),bool);mask[4:9]=False
        self.assertGreater(max_boundary_jump(q,mask,30),500)
        fixed=match(q,mask);self.assertLess(max_boundary_jump(fixed,mask,30),1e-10)
        np.testing.assert_array_equal(fixed[mask],q[mask]);np.testing.assert_array_equal(fixed[6],q[6])

    def test_close_neighbor_required_and_airborne_abstains(self):
        p=np.zeros((13,3)); known=np.zeros(13,bool);known[[3,9]]=True
        self.assertFalse(infer(p,known,plane_y=0,body_height=1)[0])
        known[:4]=known[9:]=True
        roots,_=infer(p,known,plane_y=0,body_height=1);self.assertEqual(set(roots),set(range(4,9)))
        p[:,1]=.3;self.assertFalse(infer(p,known,plane_y=0,body_height=1)[0])
    def test_opposed_observations_are_not_a_contact_label(self):
        p=np.zeros((13,3));known=np.ones(13,bool);known[4:9]=False;p[9:,0]=.1;p[4:9,0]=.05
        roots,why=infer(p,known,plane_y=0,body_height=1)
        self.assertFalse(roots);self.assertEqual(set(why.values()),{'conflicting-anchors'})
    def test_proxy_predictions_ignore_hidden_rotations_and_keep_all_input_keys(self):
        t=np.arange(13)/40
        def clip(offset):
            a=t+offset;return np.stack((a*0,a*0,np.sin(a),np.cos(a)),axis=-1)[:,None,:]
        w=np.stack([clip(i/10) for i in range(6)]);model=ai.fit(w,rank=2);known=np.ones((13,1),bool);known[4:9]=False
        original=clip(.04); a=original.copy();b=a.copy();a[~known]=np.nan;b[~known]=[.5,.5,.5,.5]
        name,x,score,probes=select(a,known,model,w);other,y,s2,p2=select(b,known,model,w)
        self.assertEqual(name,other);self.assertEqual(score,s2);self.assertEqual(probes,p2);self.assertEqual(probes,[1,2,10,11])
        np.testing.assert_array_equal(x,y);np.testing.assert_array_equal(x[known],original[known])
