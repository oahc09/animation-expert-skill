/** Draw one validated atlas record using the original, untrimmed display origin. Top-left page coordinates. */
export function drawAtlasRegion(ctx,pages,entry,left,top){
 if(!entry||!pages[entry.page])throw new Error('declared atlas page not loaded');
 const img=pages[entry.page], [x,y,w,h]=entry.region, tx=left-(entry.frame?.[0]??0),ty=top-(entry.frame?.[1]??0);
 ctx.save();try{ctx.translate(tx,ty);if(entry.rotated){ctx.translate(0,w);ctx.rotate(-Math.PI/2);}
 ctx.drawImage(img,x,y,w,h,0,0,w,h);}finally{ctx.restore();}
}

/** Rasterize into a private target; a missing later slot may not clear/partially overwrite the visible frame.
 * Supplies no timeline clock, so accepting or refusing a skin does not change animation time.
 */
export function wardrobeFrame(canvas,pages,slots,background){
 const next=document.createElement('canvas');next.width=canvas.width;next.height=canvas.height;
 const g=next.getContext('2d');g.fillStyle=background;g.fillRect(0,0,next.width,next.height);
 for(const slot of slots)drawAtlasRegion(g,pages,slot,0,0);
 const front=canvas.getContext('2d');front.save();try{
  front.resetTransform();front.globalAlpha=1;front.globalCompositeOperation='copy';front.drawImage(next,0,0);
 }finally{front.restore();}
}
