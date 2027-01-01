// Load the exported clip through the actual independent Three.js parser and animation mixer.
import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';
const [three,folder]=process.argv.slice(2);const uri=p=>pathToFileURL(path.resolve(three,p)).href;
const {GLTFLoader}=await import(uri('examples/jsm/loaders/GLTFLoader.js'));
const {AnimationMixer,LoopOnce}=await import(uri('build/three.module.js'));
globalThis.ProgressEvent??=class{constructor(type,values){Object.assign(this,values)}};
const g=JSON.parse(fs.readFileSync(path.join(folder,'guide.json'))),raw=fs.readFileSync(path.join(folder,'guide.gltf'),'utf8'),extra=JSON.parse(raw).extras;
if(JSON.stringify(extra.generatedIdsByFrame)!==JSON.stringify(g.frames.map(f=>f.generatedIds??[])))throw Error('generated keys lost provenance');
if(JSON.stringify(extra.sourceTimesUs)!==JSON.stringify(g.frames.map(f=>f.timeUs)))throw Error('lost original source timestamp');
const obj=await new GLTFLoader().parseAsync(raw,''),clip=obj.animations[0],m=new AnimationMixer(obj.scene),a=m.clipAction(clip);
a.setLoop(LoopOnce,1);a.clampWhenFinished=true;a.play();
const nodes=g.ids.map(id=>obj.scene.getObjectByName(id));let on=0,off=0,maxError=0,halfStep=0;
for(let j=0;j<g.frames.length;j++){
 const f=g.frames[j],t=Math.fround((f.timeUs-extra.sourceTimesUs[0])/1e6);m.setTime(t);
 function verify(){for(const [i,p] of f.xy.entries()){const n=nodes[i],s=p===null?0:1;if(n.scale.toArray().some(v=>v!==s))throw Error('hidden interval did not survive import '+j+':'+i);if(s){maxError=Math.max(maxError,Math.hypot(p[0]-n.position.x,p[1]+n.position.y));on++}else off++}}
 verify();if(j<g.frames.length-1){m.setTime((t+Math.fround((g.frames[j+1].timeUs-extra.sourceTimesUs[0])/1e6))/2);verify();halfStep++}
}
if(maxError>1e-4||clip.tracks.length!==2*g.ids.length)throw Error('editable guide coordinates/channels changed');
console.log(JSON.stringify({namedPoints:nodes.length,sourceFrames:g.frames.length,halfStepSamples:halfStep,clipChannels:clip.tracks.length,visibleComparisons:on,hiddenComparisons:off,maxPxError:maxError,firstTimeUs:extra.sourceTimesUs[0],lastTimeUs:extra.sourceTimesUs.at(-1)}));
