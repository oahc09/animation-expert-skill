// Author-created logical slot fixture; official parser, animation state, factory and slot implementations.
// Renderer hooks only are headless. Do not use this runner as GPU or pixel evidence.
import {readFileSync,writeFileSync} from 'node:fs';
import {loadCore} from './dragonbones-source-core.mjs';
const [src,input,out]=process.argv.slice(2),{db,driver,source}=loadCore(src);
class Slot extends db.Slot{static toString(){return '[class LogicalSlot]';}}
for(const f of ['_initDisplay','_disposeDisplay','_onUpdateDisplay','_addDisplay','_replaceDisplay','_removeDisplay','_updateZOrder','_updateVisible','_updateBlendMode','_updateColor','_updateFrame','_updateMesh','_updateTransform','_identityTransform'])Slot.prototype[f]=()=>{};
const proxy={dbInit(){},dbUpdate(){},dbClear(){},dispatchDBEvent(){},hasDBEventListener(){return false;}};
class Factory extends db.BaseFactory{
 _buildArmature(p){const a=db.BaseObject.borrowObject(db.Armature);a.init(p.armature,proxy,{},driver);return a;}
 _buildSlot(p,d,a){const s=db.BaseObject.borrowObject(Slot);s.init(d,a,{},{});return s;}
}
const f=new Factory(),data=new db.ObjectDataParser().parseDragonBonesData(JSON.parse(readFileSync(input,'utf8')),1),setup=data.getArmature('lamb');
f.addDragonBonesData(data);
const rows=[],switches=[],stopped=[];
function read(a){return a.getSlots().map(s=>({slot:s.name,index:s.displayIndex,raw:Array.from({length:s.displayFrameCount},(_,i)=>s.getDisplayFrameAt(i).rawDisplayData?.name??null),visible:s._displayFrame?.rawDisplayData?.name??null}));}
for(const ord of ['advance','seek']){
 const a=f.buildArmature('lamb',data.name);a.animation.play('turn',1);let last=0;
 for(const t of ord==='advance'?[0,1.5,2.99,3.125,4.5,5.99,6.125,7,8.99,9.125,10,11.99]:[7,4,1,10,3.25,6.75,9.5]){
   if(ord==='advance'){a.advanceTime((t-last)/24);last=t;}else {a.animation.gotoAndStopByTime('turn',t/24);a.advanceTime(0);stopped.push({ord,t,slots:read(a)});const ref=f.buildArmature('lamb',data.name);ref.animation.play('turn',1);ref.advanceTime(t/24);rows.push({ord,t,slots:read(ref)});continue;}
   rows.push({ord,t,slots:read(a)});
 }
}
for(const override of [false,true])for(const excluded of [[],['cape'],['charm']]){
 const a=f.buildArmature('lamb',data.name);
 a.animation.play('turn',1);a.advanceTime(4.25/24);
 const original=read(a);
 const ok1=f.replaceSkin(a,setup.getSkin('winter'),override,excluded);a.advanceTime(0);const winter=read(a);
 const ok2=f.replaceSkin(a,setup.defaultSkin,override,excluded);a.advanceTime(0);
 switches.push({override,excluded,ok1,ok2,original,winter,back:read(a)});
}
writeFileSync(out,JSON.stringify({source:source.commit,renderer:'headless identity, not pixels',rows,switches,stopped},null,2)+'\n');