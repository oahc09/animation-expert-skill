"""Independent hand-calculated held/linear samples; fixtures authored for this repository."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from tools.dragonbones_asset import decode,sample_offset
from tools.rig_import import InputError

ROOT=Path(__file__).resolve().parents[1]
SOURCES=[ROOT/'fixtures/import'/('dragonbones-ear.'+ext) for ext in ('json','dbbin')]

class DragonBonesBinaryMotion(unittest.TestCase):
    def test_public_import_both_serializations(self):
        with tempfile.TemporaryDirectory() as folder:
            reports=[]
            for src in SOURCES:
                out=Path(folder)/(src.suffix+'.json')
                subprocess.run([sys.executable,'animctl','import-check','--profiles','dragonbones','--input',str(src),'--report',str(out)],cwd=ROOT,check=True)
                reports.append(json.loads(out.read_text())[0])
        a,b=reports;self.assertEqual([a['format'],b['format']],['JSON','DBDT'])
        self.assertNotEqual(a['sha256'],b['sha256']);self.assertEqual(a['ir'],b['ir'])
        clip=b['ir']['clips']['ear-nod'];self.assertEqual(clip['fps'],24)
        for at,expected in [(-1,(0,0)),(0,(0,0)),(2,(2,1)),(3.5,(3.5,1.75)),(4,(4,2)),(7.999,(4,2)),(8,(8,-4)),(12,(8,-4)),(99,(8,-4))]:
            self.assertEqual(sample_offset(clip,'ear',at),expected)
        self.assertEqual(sample_offset(clip,'body',5),(0,0))
        # With body +90 degrees these are the hand-computed tip positions in world space.
        m=b['ir']['world']['body']
        for at,want in [(2,(9,25)),(4,(8,27)),(12,(14,31))]:
            dx,dy=sample_offset(clip,'ear',at);world=(m[0]*(3+dx)+m[1]*dy+m[4],m[2]*(3+dx)+m[3]*dy+m[5])
            for v,e in zip(world,want):self.assertAlmostEqual(v,e)

    def test_incomplete_file_and_unimplemented_tween_are_visible(self):
        blob=SOURCES[1].read_bytes()
        with self.assertRaisesRegex(InputError,'/offset/'):decode(blob[:-4],[])
        doc=json.loads(SOURCES[0].read_text())
        doc['armature'][0]['animation'][0]['bone'][0]['translateFrame'][0]['tweenEasing']=3
        with self.assertRaisesRegex(InputError,'tweenEasing'):decode(json.dumps(doc).encode(),[])

    def test_repeated_decodes_keep_no_source_or_clip_state(self):
        data=SOURCES[1].read_bytes()
        for i in range(100):
            ir=decode(data,[]);self.assertEqual(ir['clips']['ear-nod']['translations']['ear'][0][1],0)
            ir['clips']['ear-nod']['translations']['ear'][0][1]=i+1
