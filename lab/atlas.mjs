import {AtlasPackets} from '../adapters/web/dist/atlas-packets.js';
const $=id=>document.getElementById(id),el=$('art'),msg=$('info');
function page(id,rot,pma){const a=new Uint8Array(16*16*4);
 for(let v=0;v<4;v++)for(let u=0;u<6;u++){const A=id==='A',rgba=A?[41+29*u,47+52*v,173-13*u, [48,103,170,234][(u+v)%4]]:[210-24*u,169-31*v,51+17*u+12*v,[221,88,152,63][(2*u+v)%4]];
  const x=3+(rot?3-v:u),y=4+(rot?u:v),i=4*(16*y+x);for(let k=0;k<4;k++)a[i+k]=pma&&k<3?Math.round(rgba[k]*rgba[3]/255):rgba[k];}
 return {width:16,height:16,bytes:a,premultiplied:pma};
}
try{
 const g=el.getContext('webgl2',{alpha:true,antialias:false,premultipliedAlpha:true,preserveDrawingBuffer:true});
 if(!g)throw new Error('WebGL2 unavailable');
 const [vs,fs,fixture]=await Promise.all([fetch('../adapters/gles/atlas_packet.vert').then(x=>x.text()),fetch('../adapters/gles/atlas_packet.frag').then(x=>x.text()),fetch('../fixtures/rig/atlas-packet-plates.json').then(x=>x.json())]);
 const engine=new AtlasPackets(g,vs,fs),fb=g.createFramebuffer(),t=g.createTexture();g.bindTexture(g.TEXTURE_2D,t);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.NEAREST);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.NEAREST);
 g.texImage2D(g.TEXTURE_2D,0,g.RGBA8,32,32,0,g.RGBA,g.UNSIGNED_BYTE,null);g.bindFramebuffer(g.FRAMEBUFFER,fb);g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,t,0);
 if(g.checkFramebufferStatus(g.FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw new Error('RGBA8 framebuffer unavailable');
 function draw({orientation,mirror,pma,nested,blend},badOrder=false){
  const plate=fixture[(mirror?'mirror':'normal')+'-'+orientation],raw=badOrder?[plate.packets[0],plate.packets[2],plate.packets[1],plate.packets[3]]:plate.packets;
  for(const id of ['A','B'])engine.setPage(id,page(id,orientation==='cw',pma));
  g.bindFramebuffer(g.FRAMEBUFFER,fb);g.viewport(0,0,32,32);g.clearColor(21/255,32/255,45/255,160/255);g.clear(g.COLOR_BUFFER_BIT);
  const mapped=blend==='mixed'?raw.map(x=>({...x,blend:({base:'over',veil:'add',rim:'multiply',badge:'screen'})[x.slots[0]]})):raw;
  const draws=engine.draw(mapped,{extent:[32,32],blend:blend==='mixed'?'over':blend,ancestorOpacity:nested?[.75,.60]:[1]});
  const bytes=new Uint8Array(4096);g.readPixels(0,0,32,32,g.RGBA,g.UNSIGNED_BYTE,bytes);
  g.bindFramebuffer(g.READ_FRAMEBUFFER,fb);g.bindFramebuffer(g.DRAW_FRAMEBUFFER,null);g.blitFramebuffer(0,0,32,32,0,0,32,32,g.COLOR_BUFFER_BIT,g.NEAREST);
  const error=g.getError();if(error)throw new Error('WebGL error '+error);
  msg.textContent=draws+' 个相邻绘制批次 · '+blend+' · '+(nested?'父×子透明度 0.45':'根透明度 1');
  return bytes;
 }
 function refresh(){draw({orientation:$('orientation').value,mirror:$('mirror').checked,pma:$('pma').checked,nested:$('nested').checked,blend:$('blend').value});}
 for(const k of ['orientation','mirror','pma','nested','blend'])$(k).addEventListener('change',refresh);
 refresh();window.atlasLab={draw,renderer:g.getParameter(g.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL??g.RENDERER),dispose:()=>{engine.dispose();g.deleteFramebuffer(fb);g.deleteTexture(t);}};
}catch(e){msg.textContent=e.message;window.atlasError=e.message;}
