"""Pack original 30 fps transparent star frames into a cropped GLES atlas."""
from pathlib import Path
from PIL import Image
from tools.scene_art import landscape,comet,SIZES

def generate(folder):
    folder.mkdir(exist_ok=True,parents=True)
    landscape('D',42).save(folder/'sky.png')
    atlas=Image.new('RGBA',(2048,2048))
    rects=[]
    x=y=row=1
    for i in range(60):
        layer,_=comet(SIZES['D'],i)
        box=layer.getbbox()
        patch=layer.crop(box)
        w,h=patch.size
        if x+w>=atlas.width:
            x,y,row=1,y+row+2,0
        if y+h>=atlas.height:
            raise ValueError('atlas overflow')
        atlas.paste(patch,(x,y))
        rects.append((box[0],box[1],w,h,x,y))
        x+=w+2
        row=max(row,h)
    atlas.crop((0,0,2048,y+row+1)).save(folder/'stars.png')
    (folder/'stars.txt').write_text(''.join(' '.join(map(str,r))+'\n' for r in rects),'ascii')

if __name__=='__main__':
    generate(Path('fixtures/scene'))
