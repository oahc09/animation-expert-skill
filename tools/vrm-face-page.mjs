import {FaceMixer} from '/face-runtime.js';
import * as T from 'three';import {GLTFLoader} from '/deps/three/examples/jsm/loaders/GLTFLoader.js';import {VRMLoaderPlugin} from '/deps/@pixiv/three-vrm/lib/three-vrm.module.js';import {expressionFrame,eyeAngles,eyeRotations,faceMixerChannels} from '/face.mjs';
const loader=new GLTFLoader();loader.register(p=>new VRMLoaderPlugin(p));
const g=await loader.loadAsync('/source.vrm'),v=g.userData.vrm,src=g.parser.json.extensions.VRMC_vrm;
const w=360,h=320,view=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});view.setSize(w,h,false);document.body.replaceChildren(view.domElement);
const scene=new T.Scene();scene.background=new T.Color(0x304753);scene.add(v.scene);scene.add(new T.AmbientLight(0xffffff,1.7));const l=new T.DirectionalLight(0xffefd8,2.2);l.position.set(1,2,3);scene.add(l);
v.scene.updateMatrixWorld(true);const left=v.humanoid.getRawBoneNode('leftEye').getWorldPosition(new T.Vector3()),right=v.humanoid.getRawBoneNode('rightEye').getWorldPosition(new T.Vector3()),eye=left.clone().lerp(right,.5);const scale=left.distanceTo(right);
const camera=new T.PerspectiveCamera(26,w/h,.005,10);camera.position.copy(eye).add(new T.Vector3(0,scale*.2,scale*10.6));camera.lookAt(eye.clone().add(new T.Vector3(0,-scale*.23,0)));
const bindings=new Map;
for (const def of Object.values(src.expressions.preset))for(const bind of def.morphTargetBinds??[]){
 const n=await g.parser.getDependency('node',bind.node);const key=bind.node+':'+bind.index;if(!bindings.has(key))bindings.set(key,[]);
 n.traverse(p=>{if(p.isMesh&&p.morphTargetInfluences?.[bind.index]!=null&&!bindings.get(key).includes(p))bindings.get(key).push(p);});
}
const eyesRig=Object.fromEntries([['left','leftEye'],['right','rightEye']].map(([side,n])=>{
 const raw=v.humanoid.getRawBoneNode(n),norm=v.humanoid.getNormalizedBoneNode(n);
 return [side,{raw,norm,rest:raw.quaternion.toArray(),parent:raw.parent.getWorldQuaternion(new T.Quaternion()).toArray()}];
}));
// Keep reference vertex measurements in this browser, without roundtripping them through images.
const parts=[...new Set([...bindings.values()].flat())];let sourceVertices=null;
function matName(m){const material=Array.isArray(m.material)?m.material[0]:m.material;return material.name;}
function positions(){
 const vertices=[],bounds={};
 for(const m of parts){
  const box=new T.Box3(),a=m.geometry.getAttribute('position'),point=new T.Vector3();
  for(let i=0;i<a.count;i++){
   m.getVertexPosition(i,point);m.localToWorld(point);vertices.push(point.x,point.y,point.z);box.expandByPoint(point);
  }bounds[matName(m)]={count:a.count,min:box.min.toArray(),max:box.max.toArray()};
 }return {vertices,bounds};
}
function diffContribution(kind,rgba){
 const subset=parts.filter(m=>matName(m).startsWith(kind));
 if(!subset.length)throw Error('missing authored part '+kind);
 const old=subset.map(m=>m.visible);subset.forEach(m=>m.visible=false);view.render(scene,camera);
 const ablated=new Uint8Array(w*h*4),gl=view.getContext();gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,ablated);
 subset.forEach((m,i)=>m.visible=old[i]);let left=0,right=0;
 for(let i=0;i<w*h;i++){
  const off=i*4;if([0,1,2].some(k=>rgba[off+k]!==ablated[off+k])){if(i%w<w/2)left++;else right++;}
 }return {viewerLeft:left,viewerRight:right};
}
function read(){const out={};for(const [id,meshes] of bindings){const k=Number(id.split(':')[1]);out[id]=meshes.map(m=>m.morphTargetInfluences[k]);}return out;}
function reset(){for (const n of Object.keys(src.expressions.preset))v.expressionManager.setValue(n,0);}
function frame(input,method,yaw,pitch){
 if(method==='official'){
  reset();for(const [n,x] of Object.entries(input))v.expressionManager.setValue(n,x);v.expressionManager.update();v.lookAt.applier.applyYawPitch(yaw,pitch);
 }
 const output=expressionFrame(src.expressions,input),eyes=eyeAngles(src.lookAt,yaw,pitch);
 if(method!=='official')for(const [id,meshes] of bindings){const k=Number(id.split(':')[1]),raw=Object.entries(src.expressions.preset).reduce((s,[name,def])=>s+(def.morphTargetBinds??[]).filter(b=>b.node+':'+b.index===id).reduce((v,b)=>v+(input[name]??0)*b.weight,0),0);
    for(const m of meshes)m.morphTargetInfluences[k]=method==='naive'?raw:output.weights[id];}
 const eyeError={};for(const [k,n] of [['left','leftEye'],['right','rightEye']]){
    const rig=eyesRig[k], independent=eyeRotations(rig.parent,rig.rest,eyes[k]);
    if(method!=='official'){
      rig.norm.quaternion.fromArray(independent.normalized);
      rig.raw.quaternion.fromArray(method==='naive'?rig.rest:independent.raw);
    }
    const q=rig.norm.quaternion;
    const wanted=new T.Quaternion().setFromEuler(new T.Euler(T.MathUtils.degToRad(eyes[k].pitch),T.MathUtils.degToRad(eyes[k].yaw),0,'YXZ'));
    eyeError[k]=q.angleTo(wanted)*180/Math.PI;
 }
 v.scene.updateMatrixWorld(true);view.render(scene,camera);
 const ar=positions();let maxVertexError=null;const contribution={};const calls=view.info.render.calls;
 const image=view.domElement.toDataURL('image/png').split(',')[1];
 if(method==='official'){
  sourceVertices=ar.vertices;
  const bytes=new Uint8Array(w*h*4),gl=view.getContext();gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,bytes);
  for(const name of ['EyeIris','FaceMouth'])contribution[name]=diffContribution(name,bytes);
 }else if(method==='own'){
  maxVertexError=0;
  for(let i=0;i<ar.vertices.length;i+=3){const v=Math.hypot(ar.vertices[i]-sourceVertices[i],ar.vertices[i+1]-sourceVertices[i+1],ar.vertices[i+2]-sourceVertices[i+2]);maxVertexError=Math.max(maxVertexError,v);}
 }
 // Pairs fixed on this exact model: opposing boundaries of the skin seam from left to right.
 const lipPairs=[[952,782],[946,783],[941,784],[846,786],[839,789],[834,792],[833,795]];
 const skin=parts.find(m=>matName(m).startsWith('Face_00_SKIN'));if(!skin)throw Error('no skin surface');
 const world=i=>skin.localToWorld(skin.getVertexPosition(i,new T.Vector3()));const gaps=lipPairs.map(([upper,lower])=>world(upper).y-world(lower).y);
 return {lipSeam:gaps,vertexCount:ar.vertices.length/3,maxVertexError,contribution,bounds:method==='official'?ar.bounds:undefined,eyeRaw:Object.fromEntries(Object.entries(eyesRig).map(([k,r])=>[k,r.raw.quaternion.toArray()])), weights:read(),eyeError,groups:output.groups,image,calls};
}
window.testFace={frame,map:f=>faceMixerChannels(new FaceMixer({minCutoff:2,beta:.03,viseme:true}).sample(f).morph3d),summary:{eyeSeparation:scale,camera:camera.position.toArray(),eye:eye.toArray(),sourceNodes:Object.keys(src.expressions.preset),bindings:Object.fromEntries([...bindings].map(([k,v])=>[k,v.length])),sourceMeta:src.meta.name}};
