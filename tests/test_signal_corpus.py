import json,tempfile,unittest,wave
from pathlib import Path
import numpy as np
from tools.signal_corpus import evaluate

class LabeledRecordings(unittest.TestCase):
    def test_replays_shipping_adapter_without_treating_absent_classes_as_pass(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);rate=16000;time=np.arange(rate)/rate
            for key,samples in [('a',np.zeros(rate)),('b',.25*np.sin(2*np.pi*2600*time))]:
                with wave.open(str(p/(key+'.wav')),'wb') as w:w.setparams((1,2,rate,0,'NONE','not compressed'));w.writeframes((samples*32767).astype('<i2').tobytes())
            clips=[dict(id='silence',label='silence',file='a.wav'),dict(id='simulated-high-tone',label='blow',file='b.wav')]
            src=p/'index.json';src.write_text(json.dumps(dict(clips=clips)));r=evaluate(src,p/'counts.json')
            self.assertEqual((r['counts']['silence']['negative'],r['counts']['blow']['positive']),(1,1))
            self.assertEqual(r['unknownDeviceClips'],2);self.assertGreater(r['records'][1]['blowTimes'][0],.1)
            clips.pop();src.write_text(json.dumps(dict(clips=clips)));self.assertIsNone(evaluate(src,p/'only-negatives.json')['missFraction'])
            clips.append(dict(id='alias',label='speech',file='a.wav'));src.write_text(json.dumps(dict(clips=clips)))
            with self.assertRaisesRegex(ValueError,'duplicate audio'):evaluate(src,p/'duplicates.json')
