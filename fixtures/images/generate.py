"""Regenerate the original image fixtures using Pillow 13.0.0."""
from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).parent
tile = Image.new('RGBA', (72,48))
draw = ImageDraw.Draw(tile)
draw.rounded_rectangle((0,0,71,47), 10, fill='#184462')
draw.polygon([(8,24),(19,11),(19,37)],fill='#ffc065')
draw.line((25,24,47,24),fill='white',width=2)
draw.line((36,13,36,35),fill='white',width=2)
atlas = Image.new('RGBA',(128,96))
atlas.paste(tile.transpose(Image.Transpose.ROTATE_270),(40,12))
atlas.save(root/'atlas.png')

frames = []
for i in range(12):
    canvas = Image.new('RGBA',(128,128))
    draw = ImageDraw.Draw(canvas)
    for q, color in enumerate(['#f95367','#006b72','#f2be49','#508ada']):
        x,y = (q%2)*64,(q//2)*64
        draw.rounded_rectangle((x+4,y+4,x+59,y+59),9,fill=color)
        if q==i%4:
            draw.ellipse((x+12,y+12,x+51,y+51),fill=(0,0,0,0))
        if q==i//3:
            draw.rectangle((x+22,y+22,x+41,y+41),fill=(255,255,255,128))
    frames.append(canvas)
frames[0].save(root/'quadrants.webp',save_all=True,append_images=frames[1:],
               duration=[40,80,30]*4,lossless=True,loop=0,minimize_size=True)
