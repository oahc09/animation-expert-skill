/** WebGL2 consumer for the CPU-clipped, already-world-transformed DrawPacket stream.
 * Dedicated render context/target is owned by the caller. Never sort packets by texture.
 */
export type BlendOp='over'|'add'|'multiply'|'screen';
export interface AtlasPage {width:number;height:number;bytes:Uint8Array;premultiplied:boolean}
export interface DrawPacket {texture:string;data:number[][];slots:string[];blend?:BlendOp}
export interface PassOptions { extent:[number,number]; blend:BlendOp; ancestorOpacity:number[]; }
export function putBlend(gl:WebGL2RenderingContext,op:BlendOp){
 const factors:Record<BlendOp,[number,number]>={over:[gl.ONE,gl.ONE_MINUS_SRC_ALPHA],add:[gl.ONE,gl.ONE],multiply:[gl.DST_COLOR,gl.ONE_MINUS_SRC_ALPHA],screen:[gl.ONE,gl.ONE_MINUS_SRC_COLOR]};
 const f=factors[op];if(!f)throw new Error('unknown blend policy');gl.blendEquation(gl.FUNC_ADD);
 gl.blendFuncSeparate(f[0],f[1],gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
}
export class AtlasPackets {
 private readonly prog:WebGLProgram;private readonly vao:WebGLVertexArrayObject;private readonly vb:WebGLBuffer;
 private readonly pages=new Map<string,{texture:WebGLTexture;pma:boolean}>();private closed=false;private readonly epochs=new Map<string,number>();private readonly requests=new Map<symbol,AbortController>();
 private created=0;private released=0;
 audit(){return {closed:this.closed,pages:this.pages.size,createdTextures:this.created,releasedTextures:this.released,activeDecoders:this.requests.size};}
 gpuResources(){return {program:this.prog,vertexArray:this.vao,buffer:this.vb,textures:[...this.pages.values()].map(v=>v.texture)};}
 async loadPage(id:string,decode:(signal:AbortSignal)=>Promise<AtlasPage>):Promise<'installed'|'superseded'|'disposed'>{
  if(this.closed)return 'disposed';
  const gen=(this.epochs.get(id)??0)+1;this.epochs.set(id,gen);const token=Symbol(id),controller=new AbortController();this.requests.set(token,controller);
  try{
   let page:AtlasPage;try{page=await decode(controller.signal);}catch(err){if(this.closed)return 'disposed';if(this.epochs.get(id)!==gen)return 'superseded';throw err;}
   if(this.closed)return 'disposed';if(this.epochs.get(id)!==gen)return 'superseded';this.install(id,page);return 'installed';
  }finally{this.requests.delete(token);}
 }
 constructor(private readonly gl:WebGL2RenderingContext,vert:string,frag:string){
  const program=gl.createProgram();if(!program)throw new Error('program unavailable');this.prog=program;
  for(const [type,src] of [[gl.VERTEX_SHADER,vert],[gl.FRAGMENT_SHADER,frag]] as [number,string][]){
   const sh=gl.createShader(type);if(!sh)throw new Error('shader unavailable');
   gl.shaderSource(sh,src);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS)){const log=gl.getShaderInfoLog(sh);gl.deleteShader(sh);gl.deleteProgram(program);throw new Error('shader '+log);}
   gl.attachShader(program,sh);gl.deleteShader(sh);
  }
  gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS)){const e=gl.getProgramInfoLog(program);gl.deleteProgram(program);throw new Error('link '+e);}
  const va=gl.createVertexArray(),vb=gl.createBuffer();if(!va||!vb)throw new Error('stream unavailable');this.vao=va;this.vb=vb;
  gl.bindVertexArray(va);gl.bindBuffer(gl.ARRAY_BUFFER,vb);
  for(const [i,size,ofs] of [[0,2,0],[1,2,2],[2,4,4],[3,4,8]]){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,size,gl.FLOAT,false,48,4*ofs);}
 }
 setPage(id:string,page:AtlasPage){if(this.closed)throw new Error("renderer disposed");this.epochs.set(id,(this.epochs.get(id)??0)+1);this.install(id,page);}
 private install(id:string,page:AtlasPage){
  if(this.closed||!Number.isInteger(page.width)||!Number.isInteger(page.height)||page.width<1||page.height<1||page.bytes.length!==4*page.width*page.height)throw new Error('invalid page');
  const gl=this.gl;const t=gl.createTexture();if(!t)throw new Error('texture unavailable');gl.bindTexture(gl.TEXTURE_2D,t);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,0);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,0);gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,page.width,page.height,0,gl.RGBA,gl.UNSIGNED_BYTE,page.bytes);
  const prev=this.pages.get(id);this.pages.set(id,{texture:t,pma:page.premultiplied});this.created++;if(prev){gl.deleteTexture(prev.texture);this.released++;}
 }
 draw(packets:DrawPacket[],opts:PassOptions){
  if(this.closed)throw new Error('renderer disposed');if(opts.extent.some(x=>!Number.isFinite(x)||x<=0))throw new Error('invalid viewport');if(opts.ancestorOpacity.some(x=>!Number.isFinite(x)||x<0||x>1))throw new Error('invalid inherited alpha');
  const gl=this.gl,p=this.prog;const streams=packets.map(packet=>{
   const page=this.pages.get(packet.texture);if(!page||packet.data.length%3||packet.data.some(v=>v.length!==12||v.some(x=>!Number.isFinite(x))))throw new Error('invalid packet '+packet.texture);
   const blend=packet.blend??opts.blend;if(!['over','add','multiply','screen'].includes(blend))throw new Error('invalid packet blend');
   return {page,blend,verts:new Float32Array(packet.data.flat()),count:packet.data.length};
  });
  gl.useProgram(p);gl.bindVertexArray(this.vao);gl.bindBuffer(gl.ARRAY_BUFFER,this.vb);gl.activeTexture(gl.TEXTURE0);
  gl.uniform1i(gl.getUniformLocation(p,'page'),0);gl.uniform2fv(gl.getUniformLocation(p,'extent'),opts.extent);
  gl.uniform1f(gl.getUniformLocation(p,'inheritedOpacity'),opts.ancestorOpacity.reduce((a,b)=>a*b,1));
  gl.disable(gl.CULL_FACE);gl.disable(gl.DEPTH_TEST);gl.disable(gl.DITHER);gl.enable(gl.BLEND);putBlend(gl,opts.blend);
  for(const s of streams){putBlend(gl,s.blend);gl.bindTexture(gl.TEXTURE_2D,s.page.texture);gl.uniform1i(gl.getUniformLocation(p,'inputPMA'),+s.page.pma);
   gl.bufferData(gl.ARRAY_BUFFER,s.verts,gl.STREAM_DRAW);gl.drawArrays(gl.TRIANGLES,0,s.count);}
  return streams.length;
 }
 dispose(){
  if(this.closed)return;this.closed=true;for(const req of this.requests.values())req.abort();this.epochs.clear();
  const gl=this.gl;
  if(gl.getParameter(gl.CURRENT_PROGRAM)===this.prog)gl.useProgram(null);
  if(gl.getParameter(gl.VERTEX_ARRAY_BINDING)===this.vao)gl.bindVertexArray(null);
  for(const p of this.pages.values()){gl.deleteTexture(p.texture);this.released++;}
  this.pages.clear();gl.deleteBuffer(this.vb);gl.deleteVertexArray(this.vao);gl.deleteProgram(this.prog);
 }
}
