"""Legacy golden provenance is content-addressed; extensions must not change the default artist."""
import hashlib,json,unittest
from copy import deepcopy
from pathlib import Path
from PIL import Image
from tools.child_composition import prepare_lamb_layers
from tools.scene_art import lamb
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class ChildLayerCompatibility(unittest.TestCase):
 def test_frozen_golden_provenance_for_four_cases(self):
    actual=hashlib.sha256((digest(ROOT/'cases/lamb.json')+digest(ROOT/'tools/scene_art.py')).encode()).hexdigest()
    for code in 'ABCD':
        t=json.loads((ROOT/'fixtures/golden'/code/'trace.json').read_text())
        self.assertEqual(t['meta']['assetHash'],actual,code)
 def test_child_sits_over_scarf_but_not_face(self):
    t=json.loads((ROOT/'fixtures/golden/B/trace.json').read_text())['frames'][0];old=deepcopy(t)
    image=Image.new('RGB',(384,480),'#284051');parent=image.copy();lamb(parent,deepcopy(t))
    draw=prepare_lamb_layers(image,t)
    self.assertEqual(draw(lambda *args:None).tobytes(),parent.tobytes())
    probe=draw(lambda layer,k,anchor:layer.paste((255,12,167),(0,0,layer.width,layer.height)))
    def xy(id):
        x,y,_=t['joints'][id]['p'];return (round(384*.485+384*.393*x),round(480*.859-384*.393*(y+.60)))
    self.assertEqual(probe.getpixel(xy('eyes')),parent.getpixel(xy('eyes')))
    self.assertEqual(probe.getpixel(xy('knot')),(255,12,167));self.assertEqual(t,old)
