import copy,unittest
from tools.linked_meshes import resolve,AssetIssue,Slot
def fixture():
 root={'type':'mesh','vertices':[0,0,3,0,0,4],'uvs':[0,0,1,0,0,1],'triangles':[0,1,2]}
 link=lambda parent,**k:{'type':'linkedmesh','parent':parent,**k}
 return dict(skeleton={'spine':'4.2.22'},bones=[{'name':'body'}],slots=[{'name':'cloth','bone':'body'}],skins=[
 {'name':'winter','attachments':{'cloth':{'patch':link('base'),'sibling':link('base'),'inner':link('patch',skin='winter'),'isolated':link('base',timelines=False)}}},
 {'name':'default','attachments':{'cloth':{'base':root}}}])
class LinkedMeshTests(unittest.TestCase):
 def test_deferred_geometry_and_direct_timeline_identity(self):
  d=fixture();src=copy.deepcopy(d);r,order=resolve(d);base=r['default','cloth','base'];patch=r['winter','cloth','patch'];sibling=r['winter','cloth','sibling'];inner=r['winter','cloth','inner'];isolated=r['winter','cloth','isolated']
  self.assertIs(inner.geometry,base.geometry);self.assertEqual(inner.owner,patch.key);self.assertNotEqual(inner.owner,base.owner);self.assertEqual(order[0],base.key)
  a,b=Slot(),Slot();a.select(patch);b.select(patch);a.deform([0,2,1,0,-1,0]);a.sequence=4;a.select(patch);self.assertEqual(a.sequence,4);a.select(sibling);self.assertEqual(a.sequence,-1);self.assertEqual(a.positions(),(0,2,4,0,-1,4));self.assertEqual(b.positions(),base.geometry.xy)
  a.select(inner);self.assertFalse(a.offset);a.deform([1]*6);a.select(isolated);self.assertFalse(a.offset);a.select(None);self.assertEqual(a.positions(),());a.select(base);self.assertEqual(a.positions(),(0,0,3,0,0,4));self.assertEqual(d,src)
 def test_locations(self):
  for field,value,expected in [('parent','missing','/parent'),('parent','patch','cycle'),('unknown',3,'/unknown')]:
   d=fixture();v=d['skins'][0]['attachments']['cloth']['patch'];v[field]=value
   if value=='patch':v['skin']='winter'
   with self.assertRaisesRegex(AssetIssue,expected):resolve(d)
 def test_weighted_ffd_is_per_influence_not_per_rounded_vertex(self):
  d=fixture();d['bones'].append({'name':'hand'});root=d['skins'][1]['attachments']['cloth']['base']
  root['vertices']=[2,0,1,0,.25,1,0,1,.75,1,1,2,0,1,1,0,0,2,1];r,_=resolve(d);q=Slot();q.select(r['winter','cloth','patch'])
  matrices={'body':[1,0,0,1,0,0],'hand':[0,-1,1,0,4,0]}
  self.assertEqual(q.positions(matrices),(2.5,0,4,2,0,2));q.deform([1,0,0,2,0,1,1,0]);self.assertEqual(q.positions(matrices),(1.25,0,3,2,1,2))
  with self.assertRaises(ValueError):q.deform([0]*6)

 def test_composited_slots_same_tick_seek_and_release(self):
  from tools.linked_meshes import SlotTimeline
  import json
  from pathlib import Path
  doc=json.loads((Path(__file__).resolve().parents[1]/'fixtures/wardrobe/linked-ribbon.json').read_bytes());a,_=resolve(doc['asset'])
  for _ in range(100):
   obj=SlotTimeline(a,doc['setup'],doc['frames']);r=obj.seek(200)
   self.assertEqual(list(r),['badge','cloth']);self.assertEqual(r['cloth']['attachment'][-1],'teal');self.assertEqual(len(r['cloth']['offsets']),14)
   self.assertIsNone(obj.seek(400)['cloth']);self.assertEqual(obj.seek(300)['cloth']['offsets'],());self.assertEqual(obj.seek(200),r)
   self.assertEqual(obj.seek(500)['cloth']['attachment'][-1],'ribbon')
  for edit,expr in [({'drawOrder':['badge','badge']},'drawOrder'),({'timeUs':-1},'timeUs'),({'attachments':{'cloth':['default','badge','pin']}},'unknown attachment')]:
   bad=copy.deepcopy(doc['frames']);bad[0].update(edit)
   with self.assertRaisesRegex(AssetIssue,expr):SlotTimeline(a,doc['setup'],bad)
 def test_strict_schema_produces_precise_message(self):
  for value,what in [(None,'object required'),([], 'object required')]:
   d=fixture();d['skins'][0]['attachments']['cloth']['patch']=value
   with self.assertRaisesRegex(AssetIssue,'/skins/0/attachments/cloth/patch: attachment '+what):resolve(d)

 def test_identically_named_mesh_from_another_skin_is_a_different_timeline(self):
  d=fixture();d['skins'][1]['attachments']['cloth']['patch']=copy.deepcopy(d['skins'][1]['attachments']['cloth']['base'])
  r,_=resolve(d);a=Slot();a.select(r['winter','cloth','patch']);a.deform([1]*6);a.select(r['default','cloth','patch'])
  self.assertEqual(a.offset,());self.assertEqual(a.positions(),(0,0,3,0,0,4))
