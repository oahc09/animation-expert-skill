"""Build a reproducible authoring fixture from existing CLI weights and original asset, never overwrite source."""
import argparse,json
from pathlib import Path
from tools.layered_binding import run as bind
def main(out,cache):
    src=Path('fixtures/binding/lamb.json'); la=json.loads(src.read_text());args=argparse.Namespace(input=src,input_mask=None,out=cache,methods='graph',command='solve-weights')
    bind(args);mesh=json.loads(cache.read_text());classify=[]
    for a,b,c in mesh['faces']:
        vs=[mesh['vertices'][i] for i in (a,b,c)];x,y=[int(sum(v[i] for v in vs)/3) for i in range(2)];classify.append(la['grid'][y][x])
    d=dict(format='animation-rig-lab/1',name='Lamb · pin and polish',sourceSHA256=mesh['sourceSHA256'],vertices=mesh['vertices'],faces=mesh['faces'],regions=classify,weights=mesh['movingWeights']['graph'],pivot=mesh['pivot'],durationUs=1000000,keys=[dict(us=0,v=0),dict(us=250000,v=15),dict(us=500000,v=30),dict(us=1000000,v=-9)],studioExtras={'original':'CC0 layered lamb','artistNote':'preserve this unknown block','revision':'A'})
    assert out.resolve()!=src.resolve();out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--out',type=Path,required=True);c.add_argument('--cache',type=Path,required=True);a=c.parse_args();main(a.out,a.cache)
