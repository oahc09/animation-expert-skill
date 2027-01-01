import copy
import hashlib
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from tools.runtime_sources import audit, check_fixtures, load_fixtures, load_lock, ROOT


class RuntimeSources(unittest.TestCase):
    def setUp(self):
        self.doc=load_lock()

    def test_inventory_and_offline_boundary(self):
        self.assertEqual(audit(self.doc),{'mode':'offline-structure','status':'STRUCTURE_OK',
                         'locations':71,'licenseRevisions':11,'networkVerified':False})
        self.assertEqual(check_fixtures(load_fixtures(),ROOT),[])
        with TemporaryDirectory() as tmp:
            self.assertCountEqual(check_fixtures(load_fixtures(),Path(tmp)),['missing '+name for name in load_fixtures()])
            self.assertEqual(len(load_fixtures()),6)

    def test_mutated_lock_rejected(self):
        for mutate in (lambda s:s['sources'].pop(),lambda s:s['licenses'].pop(),
                       lambda s:s['sources'][0].update(path='../README.md'),
                       lambda s:s['sources'][0].update(lines=[-1,10]),
                       lambda s:s['sources'][0].update(id='R02'),
                       lambda s:s['sources'][0].update(expectedPrefix='f'*12)):
            doc=copy.deepcopy(self.doc)
            mutate(doc)
            with self.assertRaises(ValueError):
                audit(doc)

    def test_drift_range_and_block(self):
        data=b'example\n'
        oid=hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
        for row in self.doc['sources']+self.doc['licenses']:
            row['blob']=oid
            if 'lines' in row:
                row.update(expectedPrefix=oid[:12],lines=[1,1])
        self.assertEqual(audit(self.doc,lambda *x:data)['status'],'PASS')
        self.doc['sources'][0]['lines']=[1,2]
        self.assertEqual(audit(self.doc,lambda *x:data)['results'][0]['status'],'RANGE_ERROR')
        self.assertEqual(audit(self.doc,lambda *x:b'different')['status'],'FAIL')
        def offline(*args):
            raise OSError('network unavailable')
        self.assertEqual(audit(self.doc,offline)['status'],'BLOCKED')
