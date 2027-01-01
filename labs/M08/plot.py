"""Render the original two-joint diagnostic report. Pillow 13."""
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[2]
result = subprocess.check_output([str(Path(sys.argv[1]).resolve()), 'fixtures/rig/arm.json',
                                  'fixtures/rig/arm.gltf'], cwd=root)
report = json.loads(result)
(root / 'out' / 'rig.json').write_bytes(result)
img = Image.new('RGB', (880,510), '#f8fafc')
d = ImageDraw.Draw(img)
ink, muted, line = '#173551','#47637d','#d4dee9'
teal, coral = '#008579','#ce5327'
def label(x,y,text,size=16,color=ink):
    d.text((x,y),text,fill=color,font=ImageFont.load_default(size=size))

label(32,22,'01   World coordinates',20)
label(336,22,'02   Joint weights at bind pose',20)
for b in report['arm']:
    p=b['position']
    x,y=100+int(32*(p[0]-10)),185-int(32*(p[1]-20))
    if b['parent']>=0:
        q=report['arm'][b['parent']]['position']
        d.line((x,y,100+32*(q[0]-10),185-32*(q[1]-20)),teal,7)
    d.ellipse((x-7,y-7,x+7,y+7),ink)
    label(x+22,y-10,f"{b['id']}  ({p[0]:g}, {p[1]:g})")
mesh=report['meshes'][0]
for j,index in enumerate(mesh['joints']):
    label(442+126*j,62,report['model'][index]['id'])
for i,v in enumerate(mesh['vertices']):
    y=90+i*40
    label(340,y+6,f'Vertex {i}')
    for j,w in enumerate(v['weights']):
        x=414+126*j
        fill=tuple(round(a+(b-a)*w) for a,b in zip((226,237,242),(0,115,110)))
        d.rounded_rectangle((x,y,x+116,y+33),6,fill)
        label(x+39,y+6,f'{w:.2f}',16,'white' if w>.6 else ink)
    label(678,y+6,f"drift {v['restDelta']:.2g} m",16,muted)

d.line((32,236,848,236),line)
label(32,257,'03   Two-bone reach',20)
label(323,261,'End position',16,teal)
label(495,261,'Residual',16,coral)
label(665,261,'Target distance (m)',16,muted)
for i in (0,1,2,4,6,7):
    y=448-20*i
    d.line((60,y,825,y),line)
    label(36,y-9,str(i),14,muted)
for i in range(10):
    x=60+85*i
    label(x-4,460,str(i),14,muted)
    if i in (1,7):
        d.line((x,298,x,448),muted)
for key,color in [('end',teal),('residual',coral)]:
    d.line([(60+85*s['target'],448-20*(s[key][0] if key=='end' else s[key]))
            for s in report['ik']],color,4)
img.save(Path(__file__).with_name('rig.png'))
