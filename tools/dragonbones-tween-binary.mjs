// Serialize only original studio test data; source-runtime-packed arrays provide an independent binary writer.
import {readFileSync,writeFileSync} from 'node:fs';
import {loadCore} from './dragonbones-source-core.mjs';
const [dir,src,out]=process.argv.slice(2),{db}=loadCore(dir),doc=JSON.parse(readFileSync(src));
const model=new db.ObjectDataParser().parseDragonBonesData(doc,1),arm=model.getArmature('lamb'),a=arm.getAnimation('ear-nod');
const head=structuredClone(doc),clip=head.armature[0].animation[0];
clip.offset=[a.frameIntOffset,a.frameFloatOffset,a.frameOffset];
clip.bone={ear:a.getBoneTimelines('ear').flatMap(t=>[t.type,t.offset])};
const pieces=[],offsets=[];let size=0;
for(const [key,make] of [['intArray',Int16Array],['floatArray',Float32Array],['frameIntArray',Int16Array],['frameFloatArray',Float32Array],['frameArray',Int16Array],['timelineArray',Uint16Array]]){
 const aligned=Math.ceil(size/make.BYTES_PER_ELEMENT)*make.BYTES_PER_ELEMENT;
 pieces.push(Buffer.alloc(aligned-size));const bytes=Buffer.from(make.from(model[key]).buffer);pieces.push(bytes);offsets.push(aligned,bytes.length);size=aligned+bytes.length;
}
head.offset=offsets;const h=Buffer.from(JSON.stringify(head)),p=Buffer.alloc(12);p.write('DBDT');p.writeUInt32LE(Math.ceil(h.length/4)*4,8);
writeFileSync(out,Buffer.concat([p,h,Buffer.alloc((4-h.length%4)%4,32),...pieces]));