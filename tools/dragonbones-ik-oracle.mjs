// Pinned official parser/factory/IK solver on original authored inputs; no renderer needed.
import {readFileSync,writeFileSync} from 'node:fs';import {loadCore} from './dragonbones-source-core.mjs';
const [dir,output]=process.argv.slice(2),{db,source,driver}=loadCore(dir);
const proxy={dbInit(){},dbUpdate(){},dbClear(){},dispatchDBEvent(){},hasDBEventListener(){return false;}};
class Factory extends db.BaseFactory{_buildArmature(p){const a=db.BaseObject.borrowObject(db.Armature);a.init(p.armature,proxy,{},driver);return a;}}
const rows=[];
for(const mirrored of [false,true])for(const bend of [false,true])for(const [gx,gy] of [[5,0],[3,4],[-4,2],[0,2],[9,0],[.5,0],[0,-6],[7,0]]){
 let tx=2,ty=-3,s=mirrored?-1:1;
 const doc={name:'fixture',version:'5.5',compatibleVersion:'5.5',frameRate:24,armature:[{name:'arm',frameRate:24,type:'Armature',
 bone:[{name:'space',transform:{x:tx,y:ty,scX:s}},{name:'upper',parent:'space',length:3},{name:'fore',parent:'upper',length:4,transform:{x:3}},{name:'target',transform:{x:tx+s*gx,y:ty+gy}}],
 ik:[{name:'reach',bone:'fore',target:'target',chain:1,bendPositive:bend,weight:1}],slot:[],skin:[],animation:[]}]};
 const f=new Factory(),data=new db.ObjectDataParser().parseDragonBonesData(doc,1);f.addDragonBonesData(data);
 const a=f.buildArmature('arm',data.name);a.advanceTime(1/24);
 const v=a.getBone('fore').globalTransformMatrix;
 rows.push({mirrored,bend,parent:[s,0,0,1,tx,ty],root:[0,0],a:3,b:4,scale:[1,1],target:[s*gx+tx,gy+ty],joint:[v.tx,v.ty],tip:[v.tx+v.a*4,v.ty+v.b*4]});
}
writeFileSync(output,JSON.stringify({source:source.commit,rows},null,2)+'\n');
