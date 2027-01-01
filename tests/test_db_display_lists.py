import copy,json,unittest
from pathlib import Path
from tools.db_display_lists import compile_slots,permutation
ROOT=Path(__file__).resolve().parents[1]
class DisplayListsCases(unittest.TestCase):
 def setUp(self):
    self.d=json.loads((ROOT/'fixtures/wardrobe/dragonbones-display-lists.json').read_text())
    self.p=compile_slots(self.d,'turn')
 def test_seek_draw_order_hidden_then_visible(self):
    for t,expected in [(7,['eyes','body']),(4,['body','eyes','cape']),(1,['body','cape','eyes']),(9,['body','cape','eyes'])]:
        q=self.p.sample(t);self.assertEqual(len(q['logicalSlots']),4);self.assertEqual([r['slot'] for r in q['logicalSlots'] if r['visible']],expected)
 def test_old_new_names_and_indices_are_distinct(self):
    d=copy.deepcopy(self.d);d['armature'][0]['skin'][1]['slot'][0]['display'][1]['name']='long'
    p=compile_slots(d,'turn')
    self.assertNotEqual(p.sample(4)['runtimeSlotFrame']['attachments']['cape'],p.sample(4,['winter'])['runtimeSlotFrame']['attachments']['cape'])
    self.assertEqual(p.sample(4)['runtimeSlotFrame']['attachments']['cape'],p.sample(4,['winter'],['cape'])['runtimeSlotFrame']['attachments']['cape'])
 def test_reject_unsupported_and_incomplete_orders(self):
    for moves in [[1],[2,-3],[1,1,2,0],[2,0,1,0]]:
        with self.assertRaises(ValueError):permutation(4,moves)
    d=copy.deepcopy(self.d);d['armature'][0]['animation'][0]['slot'][0]['displayFrame'][0]['duration']=4
    with self.assertRaises(ValueError):compile_slots(d,'turn')
    with self.assertRaises(ValueError):self.p.sample(float('nan'))
    with self.assertRaises(ValueError):self.p.sample(3,['bogus'])
