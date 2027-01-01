import {readFileSync,writeFileSync} from 'node:fs';
import {loadCore,armature} from './dragonbones-source-core.mjs';
const [dir,fixture,out]=process.argv.slice(2),{db,source,driver}=loadCore(dir);
const {document:doc,scenes}=JSON.parse(readFileSync(fixture));const armData=new db.ObjectDataParser().parseDragonBonesData(doc,1).getArmature('bell');const rows=[];
for(const s of scenes){
 const a=armature(db,armData,driver),events=[];let bin=[];
 a.eventDispatcher.hasDBEventListener=k=>k===db.EventObject.FRAME_EVENT;
 a.eventDispatcher.dispatchDBEvent=(k,e)=>{if(k===db.EventObject.FRAME_EVENT)bin.push({name:e.name,frame:e.time*16});};
 const cfg=a.animation.animationConfig;cfg.animation='pulse';cfg.fadeInTime=0;cfg.playTimes=s.loops;cfg.timeScale=s.speed;
 const state=a.animation.playConfig(cfg);
 for(const delta of s.steps){
   bin=[];a.advanceTime(delta/16);driver.advanceTime(0);
   events.push({delta,phase:state.currentTime*16,cycles:state.currentPlayTimes,done:state.isCompleted,hits:bin});
 }rows.push({id:s.id,events});
}
writeFileSync(out,JSON.stringify({source:source.commit,fps:16,rows},null,2)+'\n');
