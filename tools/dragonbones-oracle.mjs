import {readFileSync,writeFileSync} from 'node:fs';import {loadCore,armature} from './dragonbones-source-core.mjs';
const [dir,input,destination]=process.argv.slice(2),{box,db,source:v,driver}=loadCore(dir);
const c=JSON.parse(readFileSync(input)),results=[];
for(const test of c){
 const model=new db.ObjectDataParser().parseDragonBonesData(test.document,1);if(!model)throw Error('null official parse');
 const a=armature(db,model.getArmature('probe'),driver);
 a.advanceTime(0);const matrices={};
 for(const bone of a.getBones()){const m=bone.globalTransformMatrix;matrices[bone.name]=[m.a,-m.c,-m.b,m.d,m.tx,-m.ty];}
 results.push({id:test.id,world:matrices});
}
writeFileSync(destination,JSON.stringify({commit:v.commit,core:db.DragonBones.VERSION,rows:results},null,2)+'\n');console.log('official native-format setup poses',results.length);
