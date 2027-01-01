import unittest
import numpy as np
from tools.quality_gate import fixture,metrics
class IrregularTime(unittest.TestCase):
    def test_polynomial_derivatives(self):
        r=fixture();t=np.cumsum(np.resize([.01,.045,.017,.025],len(r['t'])));r['t']=t
        for power,channel,expected in ((2,2,2.),(3,3,6.)):
            q={k:v.copy() for k,v in r.items()};q['x']+=t**power
            m=metrics(r,q);np.testing.assert_allclose(m[power:,channel],expected,rtol=2e-7,atol=1e-7)
    def test_invalid_evidence_never_accepted(self):
        from tools.quality_search import assess,tune
        n=np.arange(16,dtype=float);h=n>8;k=n==0;c=n==6;bad=n.copy();bad[10]=np.nan
        with self.assertRaisesRegex(ValueError,'finite'):assess(n,bad,n,n,k,c,(2,),(2,),h)
        with self.assertRaisesRegex(ValueError,'empty'):assess(n,n,n,n,k,c,(),(),n<0)
        with self.assertRaises(ValueError):tune(n,n,~h,h,k,c,(),budget=4)
