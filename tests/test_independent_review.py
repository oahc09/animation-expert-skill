"""Synthetic protocol tests only: none is a scored question or an actual independent rating."""
import copy,json,tempfile,unittest,zipfile
from pathlib import Path
from io import BytesIO
from PIL import Image,PngImagePlugin
from tools import independent_review as ir
SHA='a'*40
def toybank():
    rows=[]
    for u in sorted(ir.EXPECTED):
        for t in ir.TYPES:
            rows.append(dict(unit=u,kind=t,sampleId=u+t,prompt='Synthetic demonstration %s %s?'%(u,t),author='example curator',expected='secret-fixture '+u+t,rubric={k:'review-only '+k for k in ir.SCORES}))
    return dict(holdoutExaminedBy='example curator',questions=rows)
class IndependentProtocol(unittest.TestCase):
    def test_blind_packet_contains_only_questions_grades_do_not_sign(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);public=root/'solver/questions.json';private=root/'jury/keys.json';bank=toybank()
            ir.blind(bank,public,private,SHA,{'example implementer'},'example solver')
            pub=public.read_bytes();key=json.loads(private.read_bytes());qs=json.loads(pub)['questions']
            self.assertEqual(len(qs),111);self.assertTrue(all(set(q)=={'id','prompt'} for q in qs))
            for secret in (b'secret-fixture',b'review-only',b'example curator'):self.assertNotIn(secret,pub)
            ans=dict(revision=SHA,questionSetSHA256=ir.digest(pub),responses=[dict(id=q['id'],response='Synthetic answer only') for q in qs]);rec=ir.collect_answers(pub,ans,SHA)
            marks=dict(judge='example independent judge',answerSHA256=rec['answerSHA256'],revision=SHA,grades=[dict(id=q['id'],points=dict(ir.SCORES),fabricated=False,evidence='synthetic record') for q in qs])
            self.assertEqual(ir.blind_scores(key,pub,ans,marks)['status'],'NEEDS_INDEPENDENT_SIGNOFF')
            marks['grades'][0]['fabricated']=True;self.assertIn(qs[0]['id'],ir.blind_scores(key,pub,ans,marks)['rejected'])
            marks['judge']='example implementer'
            with self.assertRaises(ValueError):ir.blind_scores(key,pub,ans,marks)
            marks['judge']='example independent judge';ans['responses'][0]['response']+=' changed'
            with self.assertRaises(ValueError):ir.blind_scores(key,pub,ans,marks)
            with self.assertRaisesRegex(ValueError,'never overwrite'):ir.blind(bank,public,private,SHA,{'im'},'solver')
    def test_reject_leak_reuse_roles_and_duplicate_units(self):
        with tempfile.TemporaryDirectory() as root:
            r=Path(root);p=r/'q/set';k=r/'k/key'
            for issue in ('reuse','duplicated','self','extra','same-sample','missing'):
                d=toybank();a,b=d['questions'][:2]
                if issue=='reuse':a['prompt']=json.loads(Path('tests/blind/questions.json').read_bytes())[0]['query']
                if issue=='duplicated':b['kind']=a['kind']
                if issue=='self':a['author']='solver'
                if issue=='extra':a['answerForSolver']='no'
                if issue=='same-sample':a['sampleId']=b['sampleId']
                if issue=='missing':d['questions'].pop()
                with self.assertRaises(ValueError):ir.blind(d,p,k,SHA,{'implementation'},'solver')
                self.assertFalse(p.exists());self.assertFalse(k.exists())
            with self.assertRaisesRegex(ValueError,'separate'):ir.blind(toybank(),p,p.parent/'key',SHA,{'im'},'solver')
    def test_visual_pixels_survive_identity_metadata_removed_and_disagreement_returns(self):
        with tempfile.TemporaryDirectory() as root:
            r=Path(root);files=[];info=PngImagePlugin.PngInfo();info.add_text('Author','implementer name')
            for i in range(4):
                f=r/f'candidate-SECRET-{i}.png';Image.new('RGBA',(8,7),(i+4,5,6,200)).save(f,pnginfo=info);files.append(str(f))
            p=r/'solver/rate.zip';k=r/'restricted/visual.json';src=dict(rateBy=['reviewer1','reviewer2'],implementers=['implementer'],pairs=[dict(case='L',fps=24,baselineFrames=files[:2],candidateFrames=files[2:])])
            ir.visual(src,p,k,SHA);key=json.loads(k.read_bytes());pair=key['pairs'][0];rid=pair['pair']
            with zipfile.ZipFile(p) as z:
                for m in pair['mapping']:
                    for i,v in enumerate(m['frames']):
                        img=Image.open(BytesIO(z.read(f"{rid}/{m['letter']}/{i:04d}.png")))
                        self.assertEqual(img.info,{});self.assertEqual(ir.digest(img.tobytes()),v['rgba'])
                self.assertFalse(any('SECRET' in n or 'candidate' in n for n in z.namelist()))
            def rate(rater):return dict(rater=rater,packSHA256=ir.digest(p.read_bytes()),revision=SHA,ratings=[dict(pair=rid,letter=l,scores={d:4 for d in ir.DIMENSIONS}) for l in 'AB'])
            a,b=rate('reviewer1'),rate('reviewer2');self.assertEqual(ir.scores(key,[a,b])['status'],'NEEDS_INDEPENDENT_SIGNOFF')
            b['ratings'][0]['scores']['rhythm']=2;self.assertEqual(ir.scores(key,[a,b])['reinspectRawFrames'],[dict(pair=rid,letter='A',dimension='rhythm')])
            with self.assertRaises(ValueError):ir.scores(key,[a,a])
