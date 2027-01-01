// Independent playback through the official parsers and live advancement; the headless display has no drawing hooks.
import {readFileSync,writeFileSync} from 'node:fs';
import vm from 'node:vm';
import {loadCore,armature} from './dragonbones-source-core.mjs';
const [dir,input,binary,dest]=process.argv.slice(2),{box,db,source,driver}=loadCore(dir);
const rows=[];
for(const [type,file] of [['json',input],['dbdt',binary]]){
 const bytes=readFileSync(file);
 // Both Buffer and VM types are deliberately constructed in the parser's realm.
 box.bytes=Array.from(bytes);
 const raw=type==='json'?JSON.parse(bytes.toString()):vm.runInContext('Uint8Array.from(bytes).buffer',box);
 const data=new (type==='json'?db.ObjectDataParser:db.BinaryDataParser)().parseDragonBonesData(raw,1);
 const arm=data.getArmature('lamb'),fps=arm.frameRate;
 const read=(a,at,order)=>{const b=a.getBone('ear'),m=b.globalTransformMatrix;rows.push({type,at,order,sourceAt:a.animation.lastAnimationState.currentTime*fps,world:[m.a,-m.c,-m.b,m.d,m.tx,-m.ty]});};
 const a=armature(db,arm,driver);const state=a.animation.play('ear-nod',1);if(!state)throw Error('no such animation');
 let last=0;
 for(const t of [...Array.from({length:96},(_,i)=>i/8),11.999,12,16]){
  a.advanceTime((t-last)/fps);read(a,t,'advance');last=t;
 }
 const b=armature(db,arm,driver);for(const t of [0,8,2.125,7.8,.125,4,9,3.99,6,1]){
  b.animation.gotoAndStopByTime('ear-nod',t/fps);b.advanceTime(0);read(b,t,'seek');
 }
}
writeFileSync(dest,JSON.stringify({commit:source.commit,core:db.DragonBones.VERSION,rows},null,2)+'\n');