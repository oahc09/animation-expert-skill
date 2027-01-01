"""Draw authored local basis traces evaluated by the native affine test (visual debug, not a golden)."""
import argparse,csv,math,subprocess
from pathlib import Path
from PIL import Image,ImageDraw
from tools.routing import ROOT

def draw(out):
    if out.exists():raise FileExistsError('choose a fresh output')
    out.mkdir(parents=True);csvfile=out/'axes.csv'
    subprocess.run([str(ROOT/'out/cpu/affine_test'),str(csvfile)],check=True)
    with csvfile.open() as src: rows=list(csv.DictReader(src))
    image=Image.new('RGB',(640,164),'#172739');d=ImageDraw.Draw(image)
    span=max(abs(float(q[c])) for q in rows for c in ('x0','x1','y0','y1'))
    scale=48/max(1.,span)  # one shared scale; retain long basis tips on the canvas.
    for i,row in enumerate(rows):
        x=i*160+80;y=72
        d.line((x-64,y,x+64,y),fill='#445369');d.line((x,y-54,x,y+54),fill='#445369')
        for axis,color in [('x','#ffb36b'),('y','#65d4c3')]:
            dx=float(row[axis+'0'])*scale;dy=-float(row[axis+'1'])*scale
            d.line((x,y,x+dx,y+dy),fill=color,width=3);a=math.atan2(dy,dx)
            d.polygon([(x+dx,y+dy),(x+dx-8*math.cos(a-.5),y+dy-8*math.sin(a-.5)),(x+dx-8*math.cos(a+.5),y+dy-8*math.sin(a+.5))],fill=color)
        d.text((i*160+10,127),row['name'],fill='white');d.text((i*160+10,141),'det '+format(float(row['det']),'.3f'),fill='#c6d3e0')
    image.save(out/'axes.png')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);draw(p.parse_args().out)
