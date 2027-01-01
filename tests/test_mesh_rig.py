import json
from pathlib import Path
import unittest
import numpy as np
from tools.mesh_rig import fit

def fixture(name):
    return json.loads(Path('fixtures/mesh-rig/'+name+'.json').read_text())

class MeshRig(unittest.TestCase):
    def test_closed_and_open_control(self):
        tr=fixture('box');t=fixture('tree');pin={'body':[.5,.3,.5]}
        r=fit(tr,t,16,pin)
        self.assertEqual(r['decision'],'CANDIDATE')
        self.assertGreater(r['sealedInteriorVoxels'],100);self.assertEqual(r['nodes'][0]['world'],pin['body'])
        a,b=r['nodes'];np.testing.assert_allclose(np.add(a['world'],b['localRestTranslation']),b['world'])
        op=fit(tr[2:],t,16,pin)
        self.assertEqual(op['decision'],'REVIEW');self.assertIn('NO_SEALED_INTERIOR',op['problem'])
        self.assertTrue(fit(tr,t,16,{'crown':[2,3,4]})['nodes'][1]['warnings'])
    def test_malformed(self):
        tr=fixture('box');t=fixture('tree')
        for tree,pin in [([],{}),([*t,dict(id='x',parent='x',normalized=[0,0,0])],{}),([t[0],{**t[1],'normalized':t[0]['normalized']}],{}),(t,{'unknown':[1,2,3]}),(t,{'body':[0,0,0],'crown':[0,0,0]}),([{'id':3,'normalized':[0,0,0],'parent':None}],{}),(None,{})]:
            with self.assertRaises(ValueError):fit(tr,tree,16,pin)
        with self.assertRaises(ValueError):fit(tr,t,400)
