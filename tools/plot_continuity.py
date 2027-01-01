"""Plot physical-time derivatives produced by the actual TS curve implementation."""
import argparse,csv
from pathlib import Path
from PIL import Image,ImageDraw

def plot(folder):
    with (folder/'derivatives.csv').open() as f:rows=list(csv.DictReader(f))
    im=Image.new('RGB',(760,336),'#101d29');d=ImageDraw.Draw(im)
    for r,(key,color) in enumerate(zip(('position','velocity','acceleration','jerk'),('#79ead6','#f9bc7a','#b5acff','#e5eab4'))):
        v=[float(x[key]) for x in rows];low=min(v);high=max(v);y=r*84;left=105;w=636;xx=lambda t:left+w*t/.48
        d.text((8,y+9),key,fill=color);d.text((8,y+32),f'{high:.3g}',fill='#c2d3dc');d.text((8,y+52),f'{low:.3g}',fill='#94aebb')
        d.line((left,y+72,left+w,y+72),fill='#38505a');d.line((xx(.17),y+6,xx(.17),y+72),fill='#7192a1')
        d.line([(xx(float(row['t'])),y+70-60*(x-low)/(high-low)) for row,x in zip(rows,v)],fill=color,width=2)
    im.save(folder/'derivatives.png')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);plot(p.parse_args().folder)
