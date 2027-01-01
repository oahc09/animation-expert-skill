import {Rail,Director,project,LensTimeline,fitSubjects} from '../adapters/web/dist/camera-rig.js';
const ui=document.querySelector('#take'),canvas=document.querySelector('#frame'),log=document.querySelector('#meta'),gl=canvas.getContext('webgl2',{antialias:false,alpha:false,preserveDrawingBuffer:true});
if(!gl)throw Error('WebGL2 context required');
const vertex=`#version 300 es
precision highp float;layout(location=0)in vec3 world;layout(location=1)in vec3 pigment;layout(location=2)in float size;
uniform vec3 eye,rightAxis,upAxis,forwardAxis;uniform float tanHalf,focus;out vec3 tint;out float soft;
void main(){vec3 p=world-eye;float z=dot(p,forwardAxis);vec2 xy=vec2(dot(p,rightAxis)*.5625,dot(p,upAxis))/(tanHalf);
 gl_Position=vec4(xy,z*1.004-.1002,z);float base=360.*size/(2.*tanHalf*z);
 float coc=min(7.,19.*abs(1./z-1./focus));gl_PointSize=clamp(base+2.*coc,2.,120.);soft=clamp((1.+2.*coc)/gl_PointSize,.014,.68);tint=pigment;}`;
const frag=`#version 300 es
precision highp float;in vec3 tint;in float soft;out vec4 color;
void main(){float r=length(2.*gl_PointCoord-1.);if(r>1.)discard;float a=1.-smoothstep(1.-soft,1.,r);if(a<.01)discard;color=vec4(tint,a);}`;
function compile(mode,s){const v=gl.createShader(mode);gl.shaderSource(v,s);gl.compileShader(v);if(!gl.getShaderParameter(v,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(v));return v;}
const program=gl.createProgram();for(const [m,s] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,frag]]){const v=compile(m,s);gl.attachShader(program,v);gl.deleteShader(v);}
gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));gl.useProgram(program);
const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);for(const [loc,n,offset] of [[0,3,0],[1,3,12],[2,1,24]]){gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,n,gl.FLOAT,false,28,offset);}
const casts=await (await fetch('../fixtures/camera/cast.json')).json(),rail=new Rail,director=new Director(rail);let phase=0,clock=0,active=false,raf=0;
const location=n=>gl.getUniformLocation(program,n),look=[0,.78,.33],walls=[{lo:[-.72,.4,1.95],hi:[.60,1.85,2.10]},{lo:[-.62,.45,2.64],hi:[.55,1.76,2.82]}];
const track=(a,b)=>[{us:0,value:a},{us:2000000,value:b}],lens=new LensTimeline(track(55*Math.PI/180,45*Math.PI/180),track(3.65,4.55),track(1,.94));
function draw(cut=false){const mode=ui.value,h=mode==='Hard cut',zoom=mode==='Zoom',dol=mode==='Dolly',near=mode==='Near focus',far=mode==='Far focus',shake=mode==='Shake'||mode==='Reduced motion';
 const opt=lens.at(Math.round((clock%2)*1e6));
 const c=director.step({dt:1/60,phase:(h?.17:0)+phase,look,cut,dolly:dol?.78:opt.dolly,fov:zoom?37*Math.PI/180:opt.fov,focus:near?2.25:far?5.45:opt.focus,walls:mode==='Obstacles'?walls:[],shake:shake?.07:0,reducedMotion:mode==='Reduced motion',shakeClock:clock+.73});
 const cast=casts.frames[Math.floor(clock*casts.fps)%(casts.frames.length-1)],protectedSubjects=cast.flat();
 const fit=fitSubjects(c,protectedSubjects,16/9,.08,.07);if(!fit.within)throw Error('cannot keep protagonists in safe frame');c.fov=fit.fov;
 const castUV=protectedSubjects.map(v=>project(v,c,16/9));const actorBounds=[Math.min(...castUV.map(p=>p[0])),Math.min(...castUV.map(p=>p[1])),Math.max(...castUV.map(p=>p[0])),Math.max(...castUV.map(p=>p[1]))];
 const rows=[],point=(p,color,size)=>rows.push(...p,...color,size);
 for(let z=-3;z<3;z+=.23)for(let x=-3;x<3;x+=.30)point([x,0,z],[.24,.38,.36],.016);
 // Keep focus marks isolated in color so native pixel/edge measurements are independent from camera metadata.
 const marks=[[-.66,.85,1.58],[.04,1.63,.05],[.88,.84,-1.51]],colors=[[1,.12,.14],[.16,.95,.29],[.23,.37,1]];
 marks.forEach((p,i)=>point(p,colors[i],.18));
 const actorColors=[[.92,.72,.42],[.38,.83,.76]];
 cast.forEach((joints,i)=>{for(const [a,b] of casts.links){for(let j=0;j<8;j++){const t=j/8;point(joints[a].map((n,k)=>n+(joints[b][k]-n)*t),actorColors[i],.032);}}
  point(joints[casts.bones.indexOf('head')],actorColors[i],.13);});
 gl.viewport(0,0,640,360);gl.clearColor(.057,.10,.12,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
 for(const [u,v] of [['eye',c.eye],['rightAxis',c.right],['upAxis',c.up],['forwardAxis',c.forward]])gl.uniform3fv(location(u),v);
 gl.uniform1f(location('tanHalf'),Math.tan(c.fov/2));gl.uniform1f(location('focus'),c.focus);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(rows),gl.DYNAMIC_DRAW);gl.drawArrays(gl.POINTS,0,rows.length/7);
 const debug=gl.getExtension('WEBGL_debug_renderer_info');log.textContent=JSON.stringify({take:mode,glError:gl.getError(),renderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):'unavailable',eye:c.eye,focus:c.focus,fov:c.fov,velocity:c.velocity,actorBounds,boom:c.boom,hit:c.hit,coordinates:marks.map(p=>project(p,c,16/9)),animatedFrame:Math.floor(clock*casts.fps)%(casts.frames.length-1)},null,1);
}
ui.onchange=()=>{clock=0;phase=0;if(ui.value!=='Hard cut')director.reset();draw(true);};
document.querySelector('#play').onclick=()=>{active=!active;cancelAnimationFrame(raf);let prev=performance.now();function tick(t){if(!active)return;const dt=Math.min(.05,(t-prev)/1000);prev=t;clock+=dt;phase=clock*.06;draw();raf=requestAnimationFrame(tick);}if(active)raf=requestAnimationFrame(tick);};
window.addEventListener('pagehide',()=>{active=false;cancelAnimationFrame(raf);gl.deleteBuffer(buf);gl.deleteProgram(program);rail.dispose();},{once:true});draw(true);
