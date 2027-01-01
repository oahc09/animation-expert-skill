import argparse,json,platform,subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image,ImageDraw
from shapely import geos_version_string,__version__ as shapely_version
from tools.vector_shapes import *
def rect(x,y,w,h):return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
def path(rings):return ' '.join('M'+' L'.join(f'{x:.7f} {y:.7f}' for x,y in r)+' Z' for r in rings)
def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);a=[rect(12,14,118,96),rect(28,38,30,44),rect(81,47,20,16)];b=[[[57,9],[151,72],[74,119]]]
    pred={name:boolean(a,b,name) for name in ['union','intersection','difference','xor']};pred['reverseDifference']=boolean(b,a,'difference')
    panels=dict(sourceA=a,sourceB=b,**pred);outlines={}
    for name,r in panels.items():
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="130"><path d="{path(r)}" fill="#24937b" fill-rule="evenodd"/></svg>';f=out/(name+'.svg');f.write_text(svg)
        png=out/(name+'.png');subprocess.run(['inkscape',str(f),'--export-filename='+str(png)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        outlines[name]=np.array(Image.open(png).convert('RGBA'))[:,:,3]
    from scipy.ndimage import binary_dilation
    A,B=outlines['sourceA'],outlines['sourceB']
    # Independent pixel oracles: two separately rasterized operands, compared only away from AA boundaries and their immediate neighbors.
    clean=~binary_dilation(((A>0)&(A<255))|((B>0)&(B<255)),iterations=1);on=A>127;bn=B>127
    expected=dict(union=on|bn,intersection=on&bn,difference=on&~bn,xor=on^bn,reverseDifference=bn&~on)
    board=Image.new('RGB',(4*162,2*151),'#172530');draw=ImageDraw.Draw(board);metrics={}
    for j,(name,data) in enumerate(outlines.items()):
        x=j%4*162;y=j//4*151;img=Image.open(out/(name+'.png')).convert('RGBA');board.paste(img,(x,y),img);draw.text((x+4,y+133),name,fill='white')
        if name in expected:metrics[name]=dict(interiorMismatch=int(np.sum(clean&((data>127)!=expected[name]))),stablePixels=int(clean.sum()),filledArea=filled(panels[name]).area)
    target=[np.roll(np.array(r)[::-1]*[.92,1.1]+[6,2],1,axis=0).tolist() for r in [a[2],a[0],a[1]]]
    matchResult=match(a,target);assert [r['to'] for r in matchResult]==[1,2,0]
    rep=repeat(filled(a),3.5,.5,(4,7),12,.8,.2,(70,64));assert [r['index'] for r in rep]==[2,1,0] and not repeat(filled(a),0,0,(0,0),0,1,0)
    assert all(v['interiorMismatch']==0 for v in metrics.values()) and metrics['difference']['filledArea']!=metrics['reverseDifference']['filledArea']
    board.save(out/'comparison.webp',lossless=True)
    (out/'editable.json').write_text(json.dumps(dict(paths={k:path(v) for k,v in pred.items()},topology=matchResult,repeated=rep),separators=(',',':'))+'\n')
    (out/'report.json').write_text(json.dumps(dict(backend='Shapely '+shapely_version+' / GEOS '+geos_version_string,oracle=subprocess.check_output(['inkscape','--version'],text=True).strip(),metrics=metrics,match=[r['to'] for r in matchResult],repeater=[dict(index=r['index'],alpha=r['alpha']) for r in rep],scope='Editable linear ring paths; curves must first be flattened under the user tolerance. Pixel comparison excludes AA boundaries. This is not ThorVG/Skottie identity.'),indent=2)+'\n')
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--out',required=True);run(c.parse_args().out)
