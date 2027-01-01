import unittest
from pathlib import Path
from PIL import Image
from tools.db_atlas import norm,Registry,read_region,decode_rgba,extract

class AtlasCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.page={'name':'p','imagePath':'p.png','width':4,'height':3,'scale':2,'SubTexture':[dict(name='a',x=0,y=0,width=2,height=3,rotated=True,frameX=-1,frameY=-1,frameWidth=5,frameHeight=4)]}
    def test_asymmetric_rotation_and_original_origin(self):
        pg=norm(self.page);im=Image.new('RGBA',(4,3));im.putpixel((0,0),(230,11,8,255));im.putpixel((1,2),(7,13,197,255))
        r=read_region(im,pg,pg['textures']['a'])
        self.assertEqual((pg['scale'],r.size,r.getpixel((1,2)),r.getpixel((3,1))),(.5,(5,4),(230,11,8,255),(7,13,197,255)))
        with self.assertRaises(ValueError):read_region(Image.new('RGBA',(3,4)),pg,pg['textures']['a'])
    def test_first_wins_and_only_eligible_cross_bank_fallback(self):
        dup={**self.page['SubTexture'][0],'name':'a','x':1};self.page['SubTexture'].append(dup)
        pg=norm(self.page);p2=norm({**self.page,'name':'p2'},scale=.75)
        self.assertEqual((pg['duplicates'],pg['textures']['a']['region'][0],p2['scale']),(['a'],0,.75))
        r=Registry();r.add('x',pg,False);r.add('y',p2,True);self.assertIs(r.find('x','a',True)[0],pg);self.assertIsNone(r.find('unknown','a'));self.assertIs(r.find('unknown','a',True)[0],p2)
    def test_frame_bounds_and_alpha_declaration(self):
        self.page['SubTexture'][0]['frameX']=-4
        with self.assertRaises(ValueError):norm(self.page)
        px=Image.new('RGBA',(1,1),(64,32,8,128));self.assertEqual(decode_rgba(px,'premultiplied').getpixel((0,0)),(128,64,16,128))
        self.assertEqual(decode_rgba(px,'straight').getpixel((0,0)),(64,32,8,128))
        with self.assertRaises(ValueError):decode_rgba(Image.new('RGBA',(1,1),(200,0,0,128)),'premultiplied')
    def test_conditional_missing_fallback(self):
        path=Path('fixtures/wardrobe/atlas/pages.json');self.assertEqual(extract(path,'absent','spare',True).size,(9,5))
        with self.assertRaises(ValueError):extract(path,'absent','privateBadge',True)
