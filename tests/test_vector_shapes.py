import unittest
import numpy as np
from tools.vector_shapes import filled,boolean,match,repeat
from tools.vector_boolean_case import rect
class VectorShapes(unittest.TestCase):
    def test_direction_and_touch(self):
        a=[rect(0,0,6,6)];b=[rect(3,2,4,2)]
        self.assertEqual(filled(boolean(a,b,'difference')).area,30)
        self.assertEqual(filled(boolean(b,a,'difference')).area,2)
        self.assertEqual(filled(boolean(a,b,'xor')).area,32)
        self.assertEqual(boolean(a,[rect(6,0,2,6)],'intersection'),[])
    def test_permutation_and_ambiguity(self):
        a=[rect(0,0,10,10),rect(2,4,1,1),rect(7,4,1,1)]
        b=[a[0],rect(4.5,2,1,1),rect(4.5,6,1,1)]
        with self.assertRaisesRegex(ValueError,'ambiguous'):match(a,b)
        chosen=match(a,b,mapping=[0,2,1]);self.assertTrue(chosen[1]['hole']);self.assertEqual(chosen[1]['to'],2)
        with self.assertRaisesRegex(ValueError,'hole'):match(a,b,mapping=[1,0,2])
        reordered=[a[2][::-1],np.roll(a[0],1,axis=0).tolist(),a[1]]
        m=match(a,reordered,n=40);self.assertEqual([v['to'] for v in m],[1,2,0])
        for v in m:np.testing.assert_allclose(v['a'],v['b'],atol=1e-8)
    def test_repeater_budget_and_alpha(self):
        p=filled([rect(1,2,5,6)])
        self.assertEqual(repeat(p,.8,0,(0,0),0,1,0),[])
        r=repeat(p,3,.5,(4,0),15,1,.25);self.assertEqual([x['alpha'] for x in r],[.5,.75,1])
        with self.assertRaises(ValueError):repeat(p,129,0,(0,0),0,1,0)
    def test_unequal_vertex_counts_do_not_swap_holes(self):
        a=[rect(0,0,8,8),rect(2,2,2,2)];r=a[0]
        five=[r[0],[4,0],*r[1:]];paired=match(a,[a[1][::-1],five],n=32)
        self.assertEqual([x['to'] for x in paired],[1,0])
        for x in paired:np.testing.assert_allclose(x['a'],x['b'],atol=1e-9)
