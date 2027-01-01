import json,struct,tempfile,unittest
from pathlib import Path
from tools.camera_pair_score import evaluate
class ReferenceFlow(unittest.TestCase):
    def test_unknown_truth_is_not_a_false_prediction_and_matches_compared(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);flow=p/'x.flo';flow.write_bytes(b'PIEH'+struct.pack('<ii6f',3,1,1,0,2,0,1e10,1e10))
            pred=p/'p.json';pred.write_text(json.dumps({'shape':[1,3],'start':[[0,0],[1,0],[2,0]],'predicted':{'a':[[1,0],None,[2,0]],'b':[[0,0],[3,0],None]}}))
            r=evaluate(pred,flow,p/'score');self.assertEqual((r['withGT'],r['gtUnknown']),(2,1));self.assertEqual(r['metrics']['a']['available']['mean'],0);self.assertEqual(r['metrics']['a']['unknownGTEmissions'],1)
            self.assertEqual(r['metrics']['b']['available']['count'],2);self.assertEqual(r['metrics']['b']['common']['count'],1);self.assertEqual(r['metrics']['b']['common']['mean'],1.)
            with self.assertRaises(FileExistsError):evaluate(pred,flow,p/'score')
