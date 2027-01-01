"""Render the real TypeScript Case H output via Inkscape; compare RGBA pixels."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

ROOT=Path(__file__).resolve().parents[1]

def run(out):
    out=out.resolve();out.mkdir(parents=True,exist_ok=True)
    subprocess.run(['node','check-vector-lab.mjs',str(out)],cwd=ROOT/'adapters/web',check=True)
    cli=shutil.which('inkscape')
    if not cli:raise RuntimeError('Inkscape is required for independent SVG rasterization')
    images=[]
    for name in ['before','edited','roundtrip']:
        target=out/(name+'.png')
        subprocess.run([cli,str(out/(name+'.svg')),'--export-filename='+str(target)],check=True)
        with Image.open(target) as im: images.append(im.convert('RGBA'))
    # Compare all four channels; Pillow getbbox on RGBA alone could ignore RGB-only changes.
    a,b,c=images
    changed=int(sum(a.getpixel((x,y))!=b.getpixel((x,y)) for x in range(a.width) for y in range(a.height)))
    identical=b.tobytes()==c.tobytes()
    if not changed or not identical:raise AssertionError((changed,identical))
    # Sample each hole against a control rendering with the masked shape removed.
    import xml.etree.ElementTree as ET
    tree=ET.parse(out/'before.svg');root=tree.getroot()
    for child in list(root):
        if child.attrib.get('mask')=='url(#m)':root.remove(child)
    tree.write(out/'background.svg',encoding='utf-8');subprocess.run([cli,str(out/'background.svg'),'--export-filename='+str(out/'background.png')],check=True)
    with Image.open(out/'background.png') as im:bg=im.convert('RGBA')
    for p in [(65,67),(101,92)]:
        if a.getpixel(p)!=bg.getpixel(p):raise AssertionError(('filled hole',p))
    for p in [(82,80),(107,63),(65,105)]:
        if a.getpixel(p)==bg.getpixel(p):raise AssertionError(('missing ink',p))
    board=Image.new('RGB',(480,160));board.paste(a,(0,0),a);board.paste(b,(160,0),b);board.paste(c,(320,0),c);board.save(out/'comparison.png')
    report=json.loads((out/'report.json').read_text())
    report.update(rasterizer=subprocess.check_output([cli,'--version'],text=True).strip(), changedPixels=changed,totalPixels=a.width*a.height,roundtripIdentical=identical,rgbaSHA256=[hashlib.sha256(i.tobytes()).hexdigest() for i in images],holesChecked=2,filledControls=3)
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);run(p.parse_args().out)
