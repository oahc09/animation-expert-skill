"""Compare independently imported named marks to real live callbacks; keep the large-step mismatch."""
import argparse,copy,json
from pathlib import Path
from tools.dragonbones_asset import decode
from tools.source_frame_events import EventTrack
def compare(fixture,truth):
    data=json.loads(fixture.read_bytes());oracle=json.loads(truth.read_bytes());rows=[]
    for scene,ref in zip(data['scenes'],oracle['rows'],strict=True):
        assert scene['id']==ref['id']
        doc=copy.deepcopy(data['document']);clip=doc['armature'][0]['animation'][0];clip['playTimes']=scene['loops']
        ir=decode(json.dumps(doc).encode(),[])['clips']['pulse'];t=EventTrack(ir['frames'],ir['events'],ir['playTimes'])
        start=t.duration*scene['loops'] if scene['speed']<0 else 0
        for delta,actual in zip(scene['steps'],ref['events'],strict=True):
            end=start+scene['speed']*delta
            full=t.events(start,end);compat=t.events(start,end,policy='source-small-step')
            clock=[(e['name'],e['frame']) for e in actual['hits']];pred=[(e['name'],e['at']%t.duration) for e in full['events']]
            if compat['status']=='OK' and clock!=pred:raise AssertionError((scene['id'],start,end,pred,clock))
            rows.append(dict(scene=scene['id'],start=start,end=end,officialPhase=actual['phase'],reference=clock,complete=pred,compatibility=compat['status']));start=end
    assert any(r['reference']!=r['complete'] and r['compatibility']=='SUBSTEP_REQUIRED' for r in rows)
    return {'source':oracle['source'],'total':len(rows),'matchedSmallSteps':sum(r['compatibility']=='OK' for r in rows),'guardedLargeSteps':sum(r['compatibility']!='OK' for r in rows),'rows':rows}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('fixture',type=Path);p.add_argument('oracle',type=Path);p.add_argument('out',type=Path);a=p.parse_args();r=compare(a.fixture,a.oracle);a.out.write_text(json.dumps(r,indent=2)+'\n');print(r['total'],r['matchedSmallSteps'],r['guardedLargeSteps'])
