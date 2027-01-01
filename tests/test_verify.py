import copy
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from tools.verification import verify


class CheckEvidence(unittest.TestCase):
    def test_faults(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            ref,actual=root/'ref',root/'actual'
            ref.mkdir()
            actual.mkdir()
            meta=dict(camera='ortho',alpha='straight',colorSpace='linear',path='cpu',
                      seedId='42',assetHash='four-square',device='cpu',build='test')
            f=dict(frame=0,logicalUs='0',events=[],generation=1,uploadedGeneration=1,mask=[1,0],
                   dispose='previous',joints={'arm':dict(p=[0,0,0],q=[0,0,0,1])})
            gold=dict(meta=meta,frames=[dict(f,atUs='0',image='a.png'),dict(f,atUs='20000',image='b.png')])
            (ref/'trace.json').write_text(json.dumps(gold))
            for folder in (ref,actual):
                for name in ('a.png','b.png'):
                    Image.new('RGBA',(8,8),(0,0,255,255)).save(folder/name)

            def run(name,change,expected):
                doc=copy.deepcopy(gold)
                doc['frames'][1].update(change)
                (actual/'trace.json').write_text(json.dumps(doc))
                self.assertEqual(verify(name,ref,actual,root/name),expected)
                report=json.loads((root/name/'report.json').read_text())
                if expected==1:
                    self.assertEqual(report['issues'][0]['atUs'],'20000')
                return report

            run('control',{},0)
            run('wrong_frame',dict(frame=1),1)
            run('wrong_clock',dict(logicalUs='1'),1)
            r=run('bone',dict(joints={'arm':dict(p=[1,0,0],q=[0,0,0,1])}),1)
            self.assertEqual(r['issues'][0]['joint'],'arm')
            run('dispose',dict(dispose='keep'),1)
            run('generation',dict(uploadedGeneration=0),1)
            run('mask',dict(mask=[1,1]),1)
            run('missing',dict(image='missing.png'),3)
            Image.new('RGBA',(8,8),(255,0,0,255)).save(actual/'b.png')
            run('pixel',{},1)
            self.assertTrue((root/'pixel/heat-20000.png').exists())
            meta.update(path='gpu',physical=False)
            (ref/'trace.json').write_text(json.dumps(gold))
            run('device',dict(image='a.png'),3)


if __name__=='__main__':
    unittest.main()
