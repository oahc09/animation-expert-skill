import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image
from tools.silhouette import graph

class SilhouetteTests(unittest.TestCase):
    def test_distinguish_hole_from_num_endpoints(self):
        u=np.zeros((19,19),bool)
        u[3:16,4]=1;u[3:16,14]=1;u[15,4:15]=1
        g=graph(u)
        self.assertEqual([(n['kind'],n['pixels']) for n in g['nodes']],[('end',[[4,3]]),('end',[[14,3]])])
        self.assertEqual(len(g['edges']),1);self.assertAlmostEqual(g['edges'][0]['lengthPx'],34)
        bridge=u.copy();bridge[10,4:15]=1
        gb=graph(bridge)
        self.assertEqual(gb['holes'],1);self.assertEqual(sum(n['kind']=='end' for n in gb['nodes']),2)
        cut=u.copy();cut[9,4]=0;self.assertEqual(graph(cut)['components'],2)
        spur=u.copy();spur[10,1:4]=1;self.assertEqual(sum(n['kind']=='end' for n in graph(spur)['nodes']),3)
        merged=u.copy();merged[3:16,4:15]=1
        gm=graph(merged)
        self.assertEqual(gm['holes'],0);self.assertNotEqual(gm['nodes'],g['nodes'])

    def test_closed_path_no_fictitious_bone_root(self):
        ring=np.zeros((10,10),bool);ring[2,2:8]=ring[7,2:8]=1;ring[2:8,2]=ring[2:8,7]=1
        g=graph(ring)
        self.assertEqual(g['holes'],1);self.assertEqual(g['nodes'][0]['kind'],'loop-seam')
        self.assertEqual(len(g['edges']),1);self.assertEqual(g['edges'][0]['source'],g['edges'][0]['target'])
        self.assertAlmostEqual(g['edges'][0]['lengthPx'],20)

    def test_cli_soft_edges_and_readonly_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'alpha.png';out=Path(tmp)/'g.json'
            alpha=np.zeros((9,12),np.uint8);alpha[3:6,1:5]=255;alpha[3:6,7:11]=255;alpha[4,5:7]=110
            Image.fromarray(alpha).save(p);before=p.read_bytes()
            subprocess.run([sys.executable,'animctl','propose-rig','--input-mask',str(p),'--out',str(out)],check=True)
            r=json.loads(out.read_bytes())['thresholds']
            self.assertEqual([r[k]['components'] for k in ('64','128','192')],[1,2,2])
            self.assertEqual(before,p.read_bytes())
