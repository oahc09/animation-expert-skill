import unittest
from tools.track_parameter_audit import estimate,audit
def rows(a,b):return [dict(atUs=i*50000,xy=[.5*i,2*i]) for i in range(a,b)]
class AuditTests(unittest.TestCase):
    def test_distinct_train_selection_and_contiguous_audit(self):
        q=estimate(rows(0,12),rows(12,16));self.assertEqual(q['model'],'constant-velocity');self.assertEqual(q['candidateVelocity'],[10.,40.]);self.assertEqual(q['deletedBlockCount'],4)
        self.assertLess(audit(q,rows(16,22))['rmsePx'],1e-9)
        with self.assertRaisesRegex(ValueError,'later'):audit(q,rows(15,20))
        with self.assertRaisesRegex(ValueError,'overlap'):estimate(rows(0,12),rows(9,16))
    def test_real_unknowns_do_not_get_imputed_or_silently_removed(self):
        a=rows(0,12);v=rows(12,16);t=rows(16,22);t[3]['xy']=None
        self.assertEqual(audit(estimate(a,v),t)['decision'],'UNSCORED')
        a[3]['xy']=None;self.assertEqual(estimate(a,v)['decision'],'UNKNOWN')
    def test_stationary_is_not_forced_to_nonzero_speed(self):
        a=rows(0,12);v=rows(12,17)
        for r in v:r['xy']=a[-1]['xy']
        self.assertEqual(estimate(a,v)['model'],'hold-last-observation')
