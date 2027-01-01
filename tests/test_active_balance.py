import base64,hashlib,json,math,struct,unittest,zlib
from pathlib import Path
import numpy as np
from tools.active_balance import SoftPatch,ankle_moment

class ActiveBalance(unittest.TestCase):
    def test_feedback_polarity_capacity(self):
        self.assertLess(ankle_moment(.2,.1,1),0)
        self.assertEqual(ankle_moment(.2,.1,1,1),-ankle_moment(.2,.1,1))
        self.assertEqual(ankle_moment(.2,.1,1,0),0)
        with self.assertRaises(ValueError):ankle_moment(float('nan'),0,1)

    def test_pins_pause_damping_volume_and_reset(self):
        a=SoftPatch();bad=SoftPatch(volume=False);I=np.eye(3);o=np.zeros(3)
        base=a.advance(o,I,0);V=a.signed_volume(base);worst=[0,0];peak=0
        for n in range(360):
            args=(o,I,1/240,np.array([.6,.7,0.]) if n==0 else None)
            for k,pt in enumerate((a.advance(*args),bad.advance(*args))):
                np.testing.assert_array_equal(pt[:3],base[:3]);worst[k]=max(worst[k],abs(a.signed_volume(pt)/V-1))
                if k==0:peak=max(peak,np.linalg.norm(pt[3]-base[3]))
        self.assertGreater(peak,.005)
        self.assertLess(worst[0],worst[1]/3);self.assertLess(np.linalg.norm(a.pos-base[3]),1e-5)
        stopped=a.pos.copy();np.testing.assert_array_equal(a.advance(o,I,0)[-1],stopped)
        np.testing.assert_allclose(a.advance([3,2,1],I,0,teleport=True),base+[3,2,1])
        extreme=a.advance([3,2,1],I,1/240,[0,-200,0]);self.assertGreaterEqual(a.signed_volume(extreme)/V,.07999)
        with self.assertRaises(ValueError):a.advance(o,I,.1)
        with self.assertRaises(ValueError):a.advance(o,-I,0)

    def test_display_cadences_feed_same_timestamp_substeps(self):
        def sample(fps):
            a=SoftPatch();k=0;result=[]
            for frame in range(fps):
                for sub in range(240//fps):
                    t=k/240;o=np.array([.04*math.sin(8*t),0.,0.]);q=a.advance(o,np.eye(3),1/240,[.4,0,0] if k==24 else None);k+=1
                    if k%8==0:result.append(q.copy())
            return result
        for fps in (60,120):np.testing.assert_array_equal(sample(30),sample(fps))

    def test_real_frame_streams_preserve_failures(self):
        j=json.loads((Path(__file__).resolve().parents[1]/'reports/v1.0.1/host/active-balance/report.json').read_text())
        for row in j['trials']:
            data=zlib.decompress(base64.b64decode(row['frames']));self.assertEqual(hashlib.sha256(data).hexdigest(),row['frameSHA256'])
            rows=list(struct.iter_unpack('<BBI',data));self.assertEqual(len(rows),720)
            self.assertTrue(all(mask<=3 and sat<=17 for mask,sat,_ in rows))
            self.assertEqual(row['doubleSupportSteps'],sum(mask==3 for mask,_,_ in rows))
            if row['hipControl'] and row['feedback']==-1 and abs(row['pushMS'])<=.2:
                self.assertEqual(row['status'],'UPRIGHT');self.assertLessEqual(max(p for _,_,p in rows),10000)
        self.assertEqual(len(j['surfaceEvidence']['frames']),6)
