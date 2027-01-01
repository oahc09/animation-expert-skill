"""Draw measured samples from the CPU lab. Usage: python plot.py path/to/curve_test"""
from pathlib import Path
import subprocess
import csv
import sys
from PIL import Image, ImageDraw, ImageFont

raw = subprocess.check_output([str(Path(sys.argv[1]).resolve()), '--csv'], text=True)
rows = [list(map(float, r)) for r in list(csv.reader(raw.splitlines()))[1:]]
chart = Image.new('RGB',(900,570),'#fafaf7')
d = ImageDraw.Draw(chart)
font = ImageFont.load_default(size=16)
small = ImageFont.load_default(size=14)
colors = ['#445e79','#e7663c','#008475']
for i,name in enumerate(['Linear','Anticipation','Landing cushion']):
    x=80+240*i
    d.line((x,31,x+28,31),colors[i],4)
    d.text((x+38,20),name,fill='#182e45',font=font)
for j,(label,ticks) in enumerate([('Height (px)',[-20,0,25,50,75,100]),('Vertical speed (px/s)',[-400,-200,0,200,400,600])]):
    top = 100+j*244
    def y(v):
        return top+176*(ticks[-1]-v)/(ticks[-1]-ticks[0])
    d.text((80,top-32),label,fill='#182e45',font=font)
    for v in ticks:
        d.line((78,y(v),850,y(v)),'#a3b1bb' if not v else '#dee4e7')
        d.text((66,y(v)),str(v),fill='#445e79',font=small,anchor='rm')
    for i in range(6):
        x = 78+772*i/5
        d.text((x,top+185),f'{i/5:.1f}s',fill='#445e79',font=small,anchor='mt')
    for k,color in enumerate(colors):
        pts=[(78+772*r[0],y(r[1+3*j+k])) for r in rows]
        d.line(pts,color,width=5-k,joint='curve')
        if j:
            print(k,'landing min px/s',min(r[4+k] for r in rows if r[0]>.5))
chart.save(Path(__file__).with_name('jump.png'))
