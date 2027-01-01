import * as T from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {VRMLoaderPlugin} from '/deps/@pixiv/three-vrm/lib/three-vrm.module.js';import {springProfile} from '/solver.mjs';
const load=async()=>{const l=new GLTFLoader();l.register(p=>new VRMLoaderPlugin(p));const g=await l.loadAsync('/source.vrm');
 const n=await Promise.all(g.parser.json.nodes.map((_,i)=>g.parser.getDependency('node',i)));g.scene.updateMatrixWorld(true);
 return {g,n,v:g.userData.vrm,ext:g.parser.json.extensions.VRMC_springBone};};
const actors=await Promise.all([load(),load(),load()]);const [a,b,c]=actors;
for(const r of [b,c])r.s=springProfile(T,r.ext,r.n);
const ref=a.v.springBoneManager,ids=b.s.ids;
const moves=['head','chest','leftUpperArm'];for(const r of actors){r.ctrl=moves.map(m=>r.v.humanoid.getRawBoneNode(m));r.bind=r.ctrl.map(n=>n.quaternion.clone());}
const win=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});win.setSize(320,380,false);document.body.replaceChildren(win.domElement);
const scene=new T.Scene();scene.background=new T.Color(0x354a59);scene.add(new T.AmbientLight(0xffffff,1.5));const lit=new T.DirectionalLight(0xfff2db,2);lit.position.set(1.2,2,3);scene.add(lit);
for(const r of actors)scene.add(r.g.scene);
const cam=new T.PerspectiveCamera(26,320/380,.01,12);cam.position.set(.28,1.36,1.42);cam.lookAt(0,1.26,0);
const pixel=i=>{actors.forEach((r,j)=>r.g.scene.visible=i===j);win.render(scene,cam);return win.domElement.toDataURL('image/png').split(',')[1];};
function move(r,t){r.g.scene.position.set(.14*Math.sin(t*4.7),.045*Math.sin(t*7.3),.06*Math.cos(t*6)-.06);
 r.ctrl.forEach((n,i)=>{n.quaternion.copy(r.bind[i]).multiply(new T.Quaternion().setFromEuler(new T.Euler(i===2?1.1*Math.sin(t*7):.18*Math.sin(t*4),i===0?.7*Math.sin(t*5):.17*Math.sin(t*3),i===2?.7*Math.sin(t*8):.15*Math.sin(t*4.4))));n.updateMatrix();});
 r.g.scene.updateMatrixWorld(true);r.v.nodeConstraintManager?.update();r.g.scene.updateMatrixWorld(true);
}
function metrics(r){let maxM=0,maxQ=0;for(const id of ids){const expected=a.n[id],actual=r.n[id];maxM=Math.max(maxM,expected.getWorldPosition(new T.Vector3()).distanceTo(actual.getWorldPosition(new T.Vector3())));
 const q=expected.quaternion,p=actual.quaternion;maxQ=Math.max(maxQ,Math.min(Math.hypot(...q.toArray().map((v,j)=>v-p.toArray()[j])),Math.hypot(...q.toArray().map((v,j)=>v+p.toArray()[j]))));}return {maxM,maxQ};}
function reset(){for(const r of actors){r.g.scene.position.set(0,0,0);r.ctrl.forEach((n,i)=>{n.quaternion.copy(r.bind[i]);n.updateMatrix();});r.g.scene.updateMatrixWorld(true);r.v.nodeConstraintManager?.update();r.g.scene.updateMatrixWorld(true);}
 ref.reset();b.s.reset();c.s.reset();for(const r of actors)r.g.scene.updateMatrixWorld(true);}
function tick(time,dt,snap){for(const r of actors)move(r,time);ref.update(dt);b.s.step(dt);c.s.step(dt,{skipContacts:true});for(const r of actors)r.g.scene.updateMatrixWorld(true);
 return {time,dt,candidate:metrics(b),withoutColliders:metrics(c),stats:b.s.stats,images:snap?[0,1,2].map(pixel):null};}
function detail(){return [...ref.joints].map(j=>{const id=a.n.indexOf(j.bone),x=b.s.inspect(id);return {id,name:j.bone.name,cur:j._currentTail.toArray(),prev:j._prevTail.toArray(),p:j.bone.getWorldPosition(new T.Vector3()).toArray(),len:j.worldSpaceBoneLength,bind:j._initialLocalRotation.toArray(),own:x};});}
function calendar(hz){
 reset();let ticks=0;for(let i=1;i<=hz;i++){const due=Math.floor(i*60/hz);
   while(ticks<due)tick(++ticks/60,1/60,false);
   if(i%2===0)b.s.step(0);
 }
 const pack=()=>ids.flatMap(i=>b.n[i].quaternion.toArray());const end=pack();const zeroSamples=b.s.stats.samples;
 for(let i=0;i<2*hz;i++)b.s.step(0);
 const frozen=pack().every((v,j)=>v===end[j])&&zeroSamples===b.s.stats.samples;
 return {ticks,hz,end,frozen,samples:zeroSamples};
}
function translated(){
 reset();for(let i=1;i<=15;i++)tick(i/60,1/60,false);
 const shift=new T.Vector3(2.4,-.8,.63);b.s.translateHistory(shift.toArray());let maxM=0,maxQ=0;
 for(let i=16;i<40;i++){
   for(const r of [a,b])move(r,i/60);
   b.g.scene.position.add(shift);b.g.scene.updateMatrixWorld(true);
   ref.update(1/60);b.s.step(1/60);
   for(const r of [a,b])r.g.scene.updateMatrixWorld(true);
   for(const id of ids){const pa=a.n[id].getWorldPosition(new T.Vector3()),pb=b.n[id].getWorldPosition(new T.Vector3());maxM=Math.max(maxM,pb.sub(shift).distanceTo(pa));
    const qa=a.n[id].quaternion,qb=b.n[id].quaternion;maxQ=Math.max(maxQ,Math.min(Math.hypot(...qa.toArray().map((v,j)=>v-qb.toArray()[j])),Math.hypot(...qa.toArray().map((v,j)=>v+qb.toArray()[j]))));}
 }return {frames:24,offset:shift.toArray(),maxM,maxQ};
}
function rejected(){const invalid=[{...a.ext,specVersion:'1.1'},{...a.ext,springs:[{...a.ext.springs[0],center:0}]},{...a.ext,colliders:[{node:2,shape:{plane:{}}}]},{...a.ext,springs:[{...a.ext.springs[0],colliderGroups:[900]}]}];
 return invalid.map(def=>{try{springProfile(T,def,b.n);return false;}catch{return true;}});}
window.spring={reset,tick,detail,calendar,translated,rejected,original:{official:ref.joints.size,groups:a.ext.springs.length,types:a.ext.colliders.map(c=>Object.keys(c.shape)[0]),owned:ids.length}};
