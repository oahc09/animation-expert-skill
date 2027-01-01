// Run the exact official Pixi 8 CPU mesh arithmetic on official live Slot and GeometryData.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';import vm from 'node:vm';import {createRequire} from 'node:module';
import {loadCore} from './dragonbones-source-core.mjs';
const ts=createRequire(import.meta.url)('../adapters/web/node_modules/typescript');
const [dir,pixi,input,output]=process.argv.slice(2),{db,driver,source}=loadCore(dir);
const bytes=readFileSync(pixi),blob=createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');
if(blob!=='263a1f5c443d80cad07c70c3d71f2385a34a3dec')throw Error('expected official Pixi8 slot @ pinned commit');
const code=bytes.toString(),file=ts.createSourceFile('PixiSlot.ts',code,ts.ScriptTarget.Latest,true);
let body;function visit(n){if(ts.isClassDeclaration(n)&&n.name?.text==='PixiSlot'){
  body=n.members.find(m=>m.name?.text==='_updateMesh').body.getText(file);
}ts.forEachChild(n,visit);}visit(file);if(!body)throw Error('method not found');
const js=ts.transpileModule('function mesh()'+body,{compilerOptions:{target:ts.ScriptTarget.ES2018}}).outputText;
const sandbox=vm.createContext({BinaryOffset:db.BinaryOffset,BoneType:db.BoneType});vm.runInContext(js,sandbox);
// Only the host output buffer and headless renderer hooks are substitutes; animation, parsed
// data, deform state, matrix and original method body come from the locked source.
class Slot extends db.Slot{static toString(){return '[class MeshOracleSlot]';}}
for(const key of ['_initDisplay','_disposeDisplay','_onUpdateDisplay','_addDisplay','_replaceDisplay','_removeDisplay','_updateZOrder','_updateVisible','_updateBlendMode','_updateColor','_updateFrame','_updateMesh','_updateTransform','_identityTransform'])Slot.prototype[key]=()=>{};
const proxy={dbInit(){},dbUpdate(){},dbClear(){},dispatchDBEvent(){},hasDBEventListener(){return false;}};
class Factory extends db.BaseFactory{
 _buildArmature(p){const a=db.BaseObject.borrowObject(db.Armature);a.init(p.armature,proxy,{},driver);return a;}
 _buildSlot(p,d,a){const s=db.BaseObject.borrowObject(Slot);s.init(d,a,{},{});return s;}
}
const fac=new Factory(),d=new db.ObjectDataParser().parseDragonBonesData(JSON.parse(readFileSync(input)),1);fac.addDragonBonesData(d);
const sets=[],times=[0,.25,1.5,2.99,3,3.125,3.99,4,4.125,5.5,7.9,7.99,8,8.125,10.75,11.99];
for(const sequence of [times,[5.5,0,9.75,3.25,8.5,1.5,11.5,4.75]]){
 let arm,last=0;const rows=[];
 const fresh=()=>{arm=fac.buildArmature('mask',d.name);arm.animation.play('switch',1);last=0;};
 fresh();for(const t of sequence){
  if(sequence!==times)fresh();arm.advanceTime((t-last)/24);last=t;
  const s=arm.getSlot('face'),display=s.getDisplayFrameAt(s.displayIndex),g=display.getGeometryData();
  const n=g.data.intArray[g.offset+db.BinaryOffset.GeometryVertexCount],sink=Object.create(s);
  sink._renderDisplay={vertices:new Float32Array(n*2)};sandbox.mesh.call(sink);
  const vs=sink._renderDisplay.vertices,world=arm.getBones().map(b=>{const {a,b:bb,c,d,tx,ty}=b.globalTransformMatrix;return [a,bb,c,d,tx,ty];});
  const w=s.globalTransformMatrix,projected=[];for(let i=0;i<vs.length;i+=2){
   const x=vs[i],y=vs[i+1];projected.push(g.weight?[x,y]:[w.a*x+w.c*y+w.tx,w.b*x+w.d*y+w.ty]);}
  rows.push({frame:t,index:s.displayIndex,name:display.rawDisplayData.name,geometry:g.offset,world,worldVertices:projected,sourceDeltas:[...display.deformVertices]});
 }sets.push(rows);
}
writeFileSync(output,JSON.stringify({core:source.commit,pixiBlob:blob,sets,boundary:'official CPU Pixi mesh deformation into Float32Array, no Pixi rendering/GPU submission'},null,2)+'\n');
