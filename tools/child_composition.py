"""Isolate the new pendant behind the legacy face without changing a byte of the A–D reference artist.

The calibration fixture holds its parent pose. Draw its beauty plate and foreground alpha once;
render the new child for each independent tick. The immutable caller pose is never modified.
"""
from copy import deepcopy
from PIL import Image
from tools.scene_art import lamb

def prepare_lamb_layers(background,pose):
    w,h=background.size
    if background.mode!='RGB':raise ValueError('this authored reference expects an opaque RGB backdrop')
    k=w*.393
    px=w*.485;ground=h*.859
    j=pose['joints']['knot']['p'];anchor=(px+k*j[0],ground-k*(j[1]+.60))
    beauty=background.copy();lamb(beauty,deepcopy(pose))
    # In the dedicated alpha pass only, park the pre-insertion slots (body/feet/tail/scarf)
    # off canvas. This reuses the exact ear, face and particle drawing code, not an approximate bounding box.
    upper=deepcopy(pose)
    for joint in ('body','footL','footR','hoofL','hoofR','tail','knot'):
        upper['joints'][joint]['p'][0]=-16.
    foreground=Image.new('RGBA',(w,h));lamb(foreground,upper)
    def compose(draw_child):
        image=beauty.copy()
        draw_child(image,k,anchor)
        image.paste(foreground,mask=foreground.getchannel('A'))
        return image
    return compose
