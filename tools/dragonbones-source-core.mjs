import {readFileSync,writeFileSync} from 'node:fs';import vm from 'node:vm';import {join} from 'node:path';import {createHash} from 'node:crypto';import {createRequire} from 'node:module';
const require=createRequire(import.meta.url),ts=require('../adapters/web/node_modules/typescript');
export function loadCore(dir){
const v=JSON.parse(readFileSync(join(dir,'verified.json')));if(v.commit!=='07615912ecb360437bc2eb7506cce46f49347094'||v.files.length!==37)throw Error('expected pinned core');
const files=v.files.map(({path,gitBlob})=>{const b=readFileSync(join(dir,path));if(createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex')!==gitBlob)throw Error('mismatched source');return b.toString();});
const js=ts.transpileModule(files.join('\n'),{compilerOptions:{target:ts.ScriptTarget.ES2018,module:ts.ModuleKind.None},reportDiagnostics:true});
if(js.diagnostics.some(d=>d.category===ts.DiagnosticCategory.Error))throw Error('core transpile errors');
const box={console:{info(){},warn(){},error(){},assert:(a,m)=>{if(!a)throw Error(m)}}};vm.createContext(box);vm.runInContext(js.outputText,box);const db=box.dragonBones;
const proxy={dbInit(){},dbUpdate(){},dbClear(){},dispatchDBEvent(){},hasDBEventListener(){return false;}};const driver=new db.DragonBones(proxy);return {box,db,source:v,driver};
}
export function armature(db,data,driver){
const proxy={dbInit(){},dbUpdate(){},dbClear(){},dispatchDBEvent(){},hasDBEventListener(){return false}};
 const a=db.BaseObject.borrowObject(db.Armature);a.init(data,proxy,{},driver);
 for(const d of data.sortedBones){const bone=db.BaseObject.borrowObject(db.Bone);bone.init(d,a);bone.invalidUpdate();}
a.advanceTime(0);return a;
}
