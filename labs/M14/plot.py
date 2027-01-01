"""Run graph_test, export the traces and plot the measured CPU samples."""
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[2]
lab = Path(__file__).parent
out = root/'out'/'motion.json'
out.parent.mkdir(exist_ok=True)
subprocess.run([str(Path(sys.argv[1]).resolve()),str(out)],check=True)
data = json.loads(out.read_text('utf8'))
(lab/'transition_trace.json').write_text(json.dumps(data['transitions'],indent=2)+'\n','utf8')
(lab/'weights.json').write_text(json.dumps(data['wave'],indent=2)+'\n','utf8')
img = Image.new('RGB',(900,660),'#f7f9fc')
d = ImageDraw.Draw(img)
ink,muted,light,blue,orange,green='#152e47','#465d74','#d5e0eb','#3366b5','#bd4e21','#007b74'
def label(x,y,text,color=ink,size=16):
    d.text((x,y),str(text),font=ImageFont.load_default(size=size),fill=color)
def draw_line(pts,color,width=3,closed=True):
    if closed:
        pts=pts+[pts[0]]
    d.line(pts,color,width=width,joint='curve')
def shape(points,x,y,scale,color):
    draw_line([(x+scale*a,y-scale*b) for a,b in points],color)

label(34,20,'01   Path blend  /  50%',ink,18)
label(345,20,'02   Mesh  /  25%',ink,18)
label(621,20,'03   Four-point FFD',ink,18)
shape([(0,0),(20,0),(20,12),(0,12)],40,161,7,light)
shape(data['path'],40,161,7,blue)
shape([(0,0),(10,0),(5,10)],357,161,10,light)
shape(data['mesh'],357,161,10,orange)
shape([(0,0),(10,0),(10,10),(0,10)],643,171,7,light)
grid=[(643+7*x,171-7*y) for x,y in data['ffd']]
for j in range(5):
    draw_line(grid[j*5:j*5+5],green,2,False)
    draw_line(grid[j::5],green,2,False)
label(36,188,'Original shape in light gray',muted,14)
d.line((32,217,862,217),light)
label(34,234,'04   Foot drift during contact',ink,18)
label(638,236,'Root travel (m)',muted,14)
for i in range(3):
    y=380-50*i
    label(33,y-9,['0','2.5e-16','5e-16 m'][i],muted,13)
    d.line((103,y,837,y),light)
for i in range(4):
    label(93+244*i,387,f'{i*.12:.2f}',muted,13)
draw_line([(103+734*r['advance']/.36,380-r['slip']*2e17) for r in data['contact']],blue,2,False)
d.line((32,421,862,421),light)
label(34,436,'05   Input replay',ink,18)
label(330,438,'Wind',blue)
label(446,438,'Head (rad)',orange)
label(618,438,'Ear offset (m)',green)
for i in range(3):
    y=601-58*i
    label(60,y-9,str(i-1),muted,13)
    d.line((103,y,837,y),light)
for i in range(7):
    label(91+122*i,612,f'{i*.5:.1f}s',muted,13)
for k,color in enumerate([blue,orange,green],1):
    draw_line([(103+734*r[0]/3e6,543-58*r[k]) for r in data['replay']],color,3,False)
img.save(lab/'motion.png')
