import {loadCore} from './dragonbones-source-core.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
const {db,driver,source}=loadCore(process.argv[2]);
class Slot extends db.Slot{static toString(){return '[class LogicalSlot]';}}
for(const f of ['_initDisplay','_disposeDisplay','_onUpdateDisplay','_addDisplay','_replaceDisplay','_removeDisplay','_updateZOrder','_updateVisible','_updateBlendMode','_updateColor','_updateFrame','_updateMesh','_updateTransform','_identityTransform'])Slot.prototype[f]=()=>{};
const proxy={dbInit(){},dbUpdate(){},dbClear(){},dispatchDBEvent(){},hasDBEventListener(){return false;}};
class Factory extends db.BaseFactory{
 _buildArmature(p){const a=db.BaseObject.borrowObject(db.Armature);a.init(p.armature,proxy,{},driver);return a;}
 _buildSlot(p,d,a){const s=db.BaseObject.borrowObject(Slot);s.init(d,a,{},{});return s;}
}
const base=[[-10,0],[0,0],[10,65],[65,-35],[110,20],[110,30]],summary=[];
for(const shift of [[0,0],[63,-43]])for(const weighted of [false,true])for(const constantSpeed of [false,true]){
 const path=base.map(([x,y])=>[x+shift[0],y+shift[1]]);
 const display={name:'guide',type:'path',lengths:[128],closed:false,constantSpeed,vertices:path.flat()};
 if(weighted){Object.assign(display,{weights:path.flatMap(_=>[1,0,1]),slotPose:[1,0,0,1,0,0],bonePose:[0,1,0,0,1,0,0]});}
 const doc={name:'scene',version:'5.5',compatibleVersion:'5.5',frameRate:24,armature:[{name:'bow',type:'Armature',bone:[{name:'world'},{name:'follower',parent:'world',length:15}],slot:[{name:'ribbon',parent:'world',displayIndex:0}],skin:[{name:'default',slot:[{name:'ribbon',display:[display]}]}],path:[{name:'follow',target:'ribbon',targetDisplay:'guide',bones:['follower'],positionMode:'percent',spacingMode:'fixed',rotateMode:'tangent',spacing:0,position:.25,rotateMix:1,translateMix:1}],animation:[]}]};
 const f=new Factory(),data=new db.ObjectDataParser().parseDragonBonesData(doc,1);f.addDragonBonesData(data);const arm=f.buildArmature('bow',data.name),c=arm._constraints[0],slot=arm.getSlot('ribbon'),ge=data.getArmature('bow').defaultSkin.getDisplay('ribbon','guide').geometry;
 console.log('init',weighted,constantSpeed,c?.constructor.name,!!slot._geometryData,ge.offset);if(!c)continue;
 c._updatePathVertices(ge);let world=Array.from(c._pathGlobalVertices),rows=[];
 for(let i=1;i<=19;i++){
   c.position=i/20;c._spaces=[0];c._computeBezierCurve(data.getArmature('bow').defaultSkin.getDisplay('ribbon','guide'),1,true,true,false);
   rows.push([i/20,...c._positions.slice(0,3)]);
 }
 summary.push({shift,weighted,constantSpeed,world,rows}); console.log(JSON.stringify({world,first:rows[0],mid:rows[9]}));
}writeFileSync(process.argv[3],JSON.stringify({source:source.commit,ctrl:base,summary})+'\n');
