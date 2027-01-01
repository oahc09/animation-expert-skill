"""Short synthetic records may exercise statistics but never meet device gates."""
import json
import unittest
import tempfile
from pathlib import Path
from tools.benchmark import measure
from tools.capture import parse_csv


class BenchmarkTest(unittest.TestCase):
    def test_display_clock(self):
        header=b'bench0000000000000000,false,true,60,60,0,15000000000,test\n'
        rows=(b'1000000,10,5,30,256,1024,0,7,2000000,3000000\n'
              b'17000000,10,5,30,256,1024,1,8,19000000,19666667\n'
              b'34000000,10,5,30,256,1024,2,9,-2,-1\n')
        frame,missing=parse_csv(header+rows,'bench0000000000000000',False)['frames']
        self.assertEqual((frame['frameMs'],frame['presentMs']),(2,16.666667))
        self.assertIsNone(missing['presentMs'])
        self.assertIsNone(missing['frameMs'])

    def test_short_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            samples=[dict(atUs=str(round(i*1e6/60)),animationMs=1.,constraintMs=.2,decodeMs=.1,
                          uploadMs=.1,gpuMs=None,frameMs=9.,presentMs=16.667,bytes=1024)
                     for i in range(60)]
            runs=[dict(group=name,frames=samples,temperatureC=25,throttled=False)
                  for name in ('baseline','experiment')]
            doc=dict(device='unit-test',soc='test',os='test',driver='test',build='test',power='test',
                     case='D',refreshHz=60,budgetBytes=2048,physical=True,seed=42,assetHash='test',
                     warmupSeconds=15,load=dict(bones2d=20,bones3d=64,vertices=10000,backgroundFps=30),
                     runs=runs)
            path=root/'input.json'
            path.write_text(json.dumps(doc))
            self.assertEqual(measure(root,root/'out',1,1),3)
            summary=json.loads((root/'out/report.json').read_text())
            self.assertEqual(summary['samples'],120)
            self.assertEqual(summary['devices'][0]['results'][0]['gpuMs'],'missing')
            for s in samples:
                s['animationMs']=3
            path.write_text(json.dumps(doc))
            self.assertEqual(measure(root,root/'out',1,1),1)
