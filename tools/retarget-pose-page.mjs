import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {VRMLoaderPlugin} from '/deps/@pixiv/three-vrm/lib/three-vrm.module.js';
const l=new GLTFLoader();l.register(p=>new VRMLoaderPlugin(p));
const [s,v,poses,results]=await Promise.all([new GLTFLoader().loadAsync('/source.glb'),l.loadAsync('/source.vrm'),fetch('/poses.json').then(r=>r.json()),fetch('/retrieval.json').then(r=>r.json())]);
const vrm=v.userData.vrm, roles=v.parser.json.extensions.VRMC_vrm.humanoid.humanBones;
const nodes=new Map;for(const k of Object.keys(poses[0].contact))nodes.set(k,await v.parser.getDependency('node',Number(k)));
const sourceHips=await s.parser.getDependency('node',s.parser.json.nodes.findIndex(n=>n.name==='pelvis'));
const mx=new T.AnimationMixer(s.scene), scene=new T.Scene(),ren=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});ren.setSize(320,360,false);document.body.replaceChildren(ren.domElement);
scene.background=new T.Color(0x344853);scene.add(s.scene,vrm.scene,new T.AmbientLight(0xffffff,1.6));const light=new T.DirectionalLight(0xffefd9,2.3);light.position.set(2,4,3);scene.add(light);
const grid=new T.GridHelper(10,40,0x8ba2a2,0x516972);grid.position.y=-.002;scene.add(grid);
const cam=new T.OrthographicCamera(-.96,.96,1.08,-1.08,.01,20);
const picked=results.rows.filter(v=>v.selectedTargetLocal);
function image(isSource,focus,followY=false){s.scene.visible=isSource;vrm.scene.visible=!isSource;
 const aim=new T.Vector3(focus.x,followY?focus.y:.88,focus.z);cam.position.copy(aim).add(new T.Vector3(1.08,.35,3));cam.lookAt(aim);cam.updateProjectionMatrix();ren.render(scene,cam);return {png:ren.domElement.toDataURL('image/png').split(',')[1],drawCalls:ren.info.render.calls,triangles:ren.info.render.triangles};}
function source(name,time,followY=false){mx.stopAllAction();const clip=T.AnimationClip.findByName(s.animations,name);if(!clip)throw Error(name);const act=mx.clipAction(clip);act.reset().play();act.paused=true;act.time=time;mx.update(0);s.scene.updateMatrixWorld(true);return image(true,sourceHips.getWorldPosition(new T.Vector3()),followY);}
function target(frame,expected,focus,followY=false){for(const [id,[p,q]] of Object.entries(frame)){const n=nodes.get(id);n.position.fromArray(p);n.quaternion.fromArray(q);}
 vrm.scene.updateMatrixWorld(true);vrm.nodeConstraintManager?.update();vrm.scene.updateMatrixWorld(true);let error=0;if(expected)for(const [key,xyz] of Object.entries(expected)){const pos=vrm.humanoid.getRawBoneNode(key).getWorldPosition(new T.Vector3());error=Math.max(error,pos.distanceTo(new T.Vector3(...xyz)));}
 const hip=vrm.humanoid.getRawBoneNode('hips').getWorldPosition(new T.Vector3());return {...image(false,focus?new T.Vector3(...focus):hip,followY),error};}
let lastApplied=null;
function guarded(i){const row=picked[i];
 // The previous stable pose is known and explicit; retrieval failure cannot reset or briefly play its nearest entry.
 if(row.playback.decision==='PLAY')lastApplied=row;
 if(!lastApplied)return {status:'NO_PREVIOUS_POSE'};
 return {...target(lastApplied.selectedTargetLocal,lastApplied.selectedWorld,null,true),appliedQuery:lastApplied.query};
}
window.gait={guarded,count:poses.length,pickCount:picked.length,run:(i,kind)=>{const f=poses[i];return kind==='source'?source(f.clip,f.time):target(f[kind],kind==='contact'?f.landmarks:kind==='warp'?f.warpLandmarks:null,f.root);},
match:(i,kind)=>{const f=picked[i];return kind==='held'?source(f.query,f.queryTimeS,true):kind==='selected'?source(f.source,f.selectedTimeS,true):target(f.selectedTargetLocal,f.selectedWorld,null,true);}};
