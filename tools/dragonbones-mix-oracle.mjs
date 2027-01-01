// Original pinned parser + live Armature; authored sparse tracks, masks, overfull rows and layer order.
import {readFileSync,writeFileSync} from 'node:fs';import {loadCore,armature} from './dragonbones-source-core.mjs';
const [dir,fixture,out]=process.argv.slice(2),{db,source,driver}=loadCore(dir),test=JSON.parse(readFileSync(fixture));
const doc=test.skeleton,core=new db.ObjectDataParser().parseDragonBonesData(doc,1).getArmature('little');
const rows=[];
for(const scene of test.layers){
 const arm=armature(db,core,driver);const states=[];
 for(const item of scene.layers){
   const cfg=arm.animation.animationConfig;cfg.animation=item.name;cfg.name=item.id;cfg.layer=item.level;cfg.weight=item.weight;
   cfg.fadeInTime=0;cfg.fadeOutMode=0;cfg.playTimes=1;cfg.resetToPose=false;
   if(item.mask)cfg.boneMask.push(...item.mask);
   states.push(arm.animation.playConfig(cfg));
 }
 let last=0;
 for(const t of [0.125,1.25,4.5,8.75,11.5]){
   arm.advanceTime((t-last)/24);last=t;
   let bones={};for(const name of ['body','ear','tail']){
     const b=arm.getBone(name),p=b.animationPose,m=b.globalTransformMatrix;
     bones[name]={delta:[p.x,p.y],world:[m.a,m.b,m.c,m.d,m.tx,m.ty]};
   }
   rows.push({scene:scene.id,t,bones,observed:states.map(s=>[s.name,s.layer,s._weightResult,s.currentTime*24])});
 }
}
writeFileSync(out,JSON.stringify({source:source.commit,rows},null,2)+'\n');
