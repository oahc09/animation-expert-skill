"""Compact integer-texel DragonBones JSON atlas profile. Supply pages explicitly; do not infer cross-pack ownership."""
import math
from pathlib import Path
from PIL import Image
def norm(page,*,scale=1):
    def n(d,k,default=0):
        x=d.get(k,default)
        if type(x) not in (int,float) or not math.isfinite(x):raise ValueError('finite '+k+' required')
        return x
    width,height=n(page,'width'),n(page,'height')
    if any(type(x)is not int or not 0<x<=8192 for x in (width,height)):raise ValueError('positive image dimensions up to 8192 required')
    pscale=n(page,'scale',1)
    if type(scale) not in (int,float) or not math.isfinite(scale) or scale<=0 or pscale<=0:raise ValueError('positive scale required')
    textures={};duplicates=[]
    for q in page['SubTexture']:
        k=q['name']
        if not isinstance(k,str) or not k:raise ValueError('named region required')
        if k in textures:duplicates.append(k);continue # source TextureAtlasData keeps first same-page record
        x,y,w,h=[n(q,a) for a in ('x','y','width','height')];cw=q.get('rotated',False)
        if not all(type(a) is int for a in (x,y,w,h)) or min(x,y)<0 or min(w,h)<=0 or x+w>width or y+h>height or type(cw) is not bool:raise ValueError('invalid storage region: '+k)
        fw,fh=n(q,'frameWidth'),n(q,'frameHeight');frame=None
        if fw>0 and fh>0:
            ox,oy=n(q,'frameX'),n(q,'frameY')
            if not all(type(a)is int for a in (ox,oy,fw,fh)) or max(fw,fh)>8192:raise ValueError('invalid frame')
            rw,rh=(h,w) if cw else (w,h)
            if ox>0 or oy>0 or -ox+rw>fw or -oy+rh>fh:raise ValueError('cropped region does not fit frame')
            frame=[ox,oy,fw,fh]
        textures[k]={'name':k,'region':[x,y,w,h],'rotated':cw,'frame':frame}
    return {'name':page['name'],'imagePath':page['imagePath'],'width':width,'height':height,'scale':1/pscale if scale==1 else scale,'textures':textures,'duplicates':duplicates}

class Registry:
    def __init__(self):self.banks={}
    def add(self,key,page,allow_fallback=False):
        if not isinstance(key,str) or not key:raise ValueError('named bank required')
        self.banks.setdefault(key,[]).append((page,allow_fallback))
    def find(self,key,name,auto=False):
        order=[p for p,_ in self.banks.get(key,[])]
        if auto:order += [p for bank in self.banks.values() for p,eligible in bank if eligible]
        for p in order:
            if name in p['textures']:return p,p['textures'][name]
        return None
def read_region(img,page,q):
    if img.size!=(page['width'],page['height']):raise ValueError('decoded page dimensions do not match metadata')
    x,y,w,h=q['region'];region=img.crop((x,y,x+w,y+h))
    if q['rotated']:region=region.transpose(Image.Transpose.ROTATE_90) # clockwise packing, top-left source/UI coordinates
    if not q['frame']:return region
    ox,oy,fw,fh=q['frame'];out=Image.new('RGBA',(fw,fh));out.paste(region,(-ox,-oy));return out


def decode_rgba(img,encoding):
    import numpy as np
    if encoding=='straight':return img.convert('RGBA')
    if encoding!='premultiplied':raise ValueError('declare straight or premultiplied pixels')
    p=np.asarray(img.convert('RGBA')).astype(np.uint32);rgb=p[:,:,:3];a=p[:,:,3:]
    if np.any(rgb>a):raise ValueError('premultiplied source has color above alpha')
    # Preserve alpha, decode to straight PNG; 8-bit premultiplication is not losslessly reversible.
    dst=np.concatenate(((255*rgb+a//2)//np.maximum(a,1),a),axis=2)
    return Image.fromarray(dst.astype(np.uint8))

def extract(manifest,bank,name,auto=False):
    import json
    src=json.loads(manifest.read_bytes());r=Registry()
    for row in src['pages']:
        pg=norm(row['data'],scale=row.get('explicitScale',1))
        pg['encoding']=row.get('alphaEncoding','straight')
        r.add(row['bank'],pg,row.get('fallback',False))
    hit=r.find(bank,name,auto)
    if not hit:raise ValueError('no atlas region: '+bank+'/'+name)
    pg,q=hit;rel=Path(pg['imagePath'])
    if rel.is_absolute() or len(rel.parts)!=1 or rel.suffix.lower()!='.png':raise ValueError('declare a sibling PNG atlas page')
    path=(manifest.parent/rel).resolve()
    if path.parent!=manifest.parent.resolve():raise ValueError('page outside manifest folder')
    with Image.open(path) as im:
        if im.size!=(pg['width'],pg['height']):raise ValueError('decoded page dimensions do not match metadata')
        return read_region(decode_rgba(im,pg['encoding']),pg,q)
