import {readFileSync,writeFileSync} from 'node:fs';import vm from 'node:vm';import {join} from 'node:path';import {createHash} from 'node:crypto';import {createRequire} from 'node:module';
const require=createRequire(import.meta.url),ts=require('../adapters/web/node_modules/typescript');
const [dir,input,destination]=process.argv.slice(2),v=JSON.parse(readFileSync(join(dir,'verified.json')));if(v.commit!=='07615912ecb360437bc2eb7506cce46f49347094'||v.files.length!==37)throw Error('expected pinned core');
const files=v.files.map(({path,gitBlob})=>{const b=readFileSync(join(dir,path));if(createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex')!==gitBlob)throw Error('mismatched source');return b.toString();});
const js=ts.transpileModule(files.join('\n'),{compilerOptions:{target:ts.ScriptTarget.ES2018,module:ts.ModuleKind.None},reportDiagnostics:true});
if(js.diagnostics.some(d=>d.category===ts.DiagnosticCategory.Error))throw Error('core transpile errors');
const box={console:{info(){},warn(){},error(){},assert:(a,m)=>{if(!a)throw Error(m)}}};vm.createContext(box);vm.runInContext(js.outputText,box);const db=box.dragonBones;
const proxy={dbInit(){},dbUpdate(){},dbClear(){},dispatchDBEvent(){},hasDBEventListener(){return false;}};const driver=new db.DragonBones(proxy);const c=JSON.parse(readFileSync(input)),results=[];
for(const test of c){
 const model=new db.ObjectDataParser().parseDragonBonesData(test.document,1);if(!model)throw Error('null official parse');
 const data=model.getArmature('probe'),a=db.BaseObject.borrowObject(db.Armature);a.init(data,proxy,{},driver);
 for(const d of data.sortedBones){const bone=db.BaseObject.borrowObject(db.Bone);bone.init(d,a);bone.invalidUpdate();}
 a.advanceTime(0);const matrices={};
 for(const bone of a.getBones()){const m=bone.globalTransformMatrix;matrices[bone.name]=[m.a,-m.c,-m.b,m.d,m.tx,-m.ty];}
 results.push({id:test.id,world:matrices});
}
writeFileSync(destination,JSON.stringify({commit:v.commit,core:db.DragonBones.VERSION,ts:ts.version,rows:results},null,2)+'\n');console.log('official native-format setup poses',results.length);
