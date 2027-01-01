// Independent, browser-only lifecycle oracle. This is not used to create native packets or draw expected pixels.
export async function verifyLifecycle(gl,vert,frag,fixture,engineClass){
 const canv=document.createElement('canvas');canv.width=16;canv.height=16;const c=canv.getContext('2d');
 c.fillStyle='#e88127';c.fillRect(0,0,16,16);c.fillStyle='#42b9a1';c.fillRect(4,5,6,4);
 const png=await new Promise((ok,no)=>canv.toBlob(b=>b?ok(b):no(new Error('PNG encode failed')),'image/png'));
 let decodes=0,closedImages=0,aborts=0,nativeReleased=0,submitted=0;
 const data=async()=>{const im=await createImageBitmap(png);decodes++;try{c.clearRect(0,0,16,16);c.drawImage(im,0,0);
  return {width:16,height:16,bytes:new Uint8Array(c.getImageData(0,0,16,16).data),premultiplied:false};
 }finally{im.close();closedImages++;}};
 const defer=()=>{let release;const wait=new Promise(r=>release=r);return {release,wait};};
 const receipts=[];
 for(let i=0;i<100;i++){
  const e=new engineClass(gl,vert,frag);
  if(await e.loadPage('A',data)!=='installed'||await e.loadPage('B',data)!=='installed')throw new Error('first decode missing');
  const old=e.gpuResources().textures[0],slow=defer(),afterDecode=defer();
  const stale=e.loadPage('A',async signal=>{const a=await data();afterDecode.release();await slow.wait;return a;});
  await afterDecode.wait;
  if(await e.loadPage('A',data)!=='installed')throw new Error('replacement failed');slow.release();
  if(await stale!=='superseded'||gl.isTexture(old))throw new Error('late decoder resurrected old page');
  const f=fixture['normal-upright'].packets;
  e.draw(f,{extent:[32,32],blend:'over',ancestorOpacity:[1]});submitted+=f.length;
  const h=e.gpuResources();if(!gl.isProgram(h.program)||!gl.isBuffer(h.buffer)||!gl.isVertexArray(h.vertexArray)||h.textures.some(t=>!gl.isTexture(t)))throw new Error('live GL object missing');
  const afterStart=defer(),allowEnd=defer();
  const late=e.loadPage('other',async signal=>{const a=await data();signal.addEventListener('abort',()=>aborts++,{once:true});afterStart.release();await allowEnd.wait;return a;});
  await afterStart.wait;e.dispose();e.dispose();
  if(e.audit().activeDecoders!==1)throw new Error('a pending promise was relabelled finished');
  allowEnd.release();if(await late!=='disposed')throw new Error('late completion installed after disposal');
  gl.finish();if(gl.isProgram(h.program)||gl.isBuffer(h.buffer)||gl.isVertexArray(h.vertexArray)||h.textures.some(t=>gl.isTexture(t)))throw new Error('native objects remain');
  nativeReleased+=3+h.textures.length+1; // include replaced old texture
  const a=e.audit();if(!a.closed||a.pages||a.activeDecoders||a.createdTextures!==3||a.releasedTextures!==3)throw new Error('resource ledger mismatch');
  receipts.push({...a,cycle:i+1});
 }
 if(gl.getError()!==gl.NO_ERROR||closedImages!==decodes||aborts!==100)throw new Error('backend/decoder state mismatch');
 return {cycles:100,submittedDraws:submitted,actualPngBitmapDecodes:decodes,explicitBitmapCloses:closedImages,abortedPendingLoads:aborts,
  nativeHandlesObservedReleased:nativeReleased,lastCycle:receipts.at(-1),scope:'100 real create/draw/replace/destroy; application objects and gl.is* after gl.finish(), not driver VRAM or JS heap census'};
}
