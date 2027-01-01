// Mesh-only calibration extraction from a licensed GLB. Keep author skeleton in a separate score file.
// Pass the path to the local, pinned Three module directory. Do not fetch shaders, images or sounds.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [file,root,dir]=process.argv.slice(2);
if (!file || !root || !dir)throw Error('GLB, original three directory and destination required');
const url=(p)=>pathToFileURL(path.resolve(root,p)).href;
const {GLTFLoader}=await import(url('examples/jsm/loaders/GLTFLoader.js'));
const {MeshoptDecoder}=await import(url('examples/jsm/libs/meshopt_decoder.module.js'));
const {Vector3}=await import(url('build/three.module.js'));
const buf=fs.readFileSync(file);if (buf.readUInt32LE(0)!==0x46546c67 || buf.readUInt32LE(4)!==2)throw Error('expected GLB2');
const len=buf.readUInt32LE(12),json=JSON.parse(buf.subarray(20,20+len));
if ((json.extensionsUsed||[]).some(s=>/audio/i.test(s)))throw Error('geometry-only reference required');
if ((json.buffers||[]).some(b=>b.uri))throw Error('self-contained geometry required');
for(const mesh of json.meshes)for(const p of mesh.primitives)delete p.material;
for (const k of ['materials','textures','samplers','images'])delete json[k];
const meta=Buffer.from(JSON.stringify(json));const n=(meta.length+3)&~3;const image=Buffer.alloc(20+n,32);
buf.copy(image,0,0,20);image.writeUInt32LE(n,12);meta.copy(image,20);
const packed=Buffer.concat([image,buf.subarray(20+len)]);packed.writeUInt32LE(packed.length,8);
globalThis.self=globalThis;
if(!globalThis.ProgressEvent)globalThis.ProgressEvent=class extends Event {constructor(n,v){super(n);Object.assign(this,v)}};
const loader=new GLTFLoader();loader.setMeshoptDecoder(MeshoptDecoder);
const gl=await loader.parseAsync(packed.buffer.slice(packed.byteOffset,packed.byteOffset+packed.byteLength),'');gl.scene.updateMatrixWorld(true);
let faces=[],bones=[];const v=new Vector3();gl.scene.traverse(obj=>{
 if(obj.isBone)bones.push([obj.name,obj.parent?.name??null,obj.getWorldPosition(v).toArray()]);
 if(!obj.isMesh)return;
 if(obj.isSkinnedMesh)obj.skeleton.update();
 const g=obj.geometry,index=g.index;
 for(let j=0;j<(index?.count??g.attributes.position.count);j+=3){
    let tri=[];
    for(let i=0;i<3;i++){obj.getVertexPosition(index?index.getX(j+i):j+i,v);obj.localToWorld(v);tri.push(v.toArray())}
    faces.push(tri);
 }
});
fs.mkdirSync(dir,{recursive:true});fs.writeFileSync(path.join(dir,'unlabeled-surface.json'),JSON.stringify(faces));
fs.writeFileSync(path.join(dir,'authored-pivots.score-only.json'),JSON.stringify(bones));
const human=json.extensions?.VRMC_vrm?.humanoid?.humanBones;
if(human){const record={};for(const [k,{node}] of Object.entries(human)){const o=await gl.parser.getDependency('node',node);record[k]={name:o.name,world:o.getWorldPosition(v).toArray()}}fs.writeFileSync(path.join(dir,'humanoid-roles.score-only.json'),JSON.stringify(record))}
console.log(JSON.stringify({triangles:faces.length,authoredJoints:bones.length}));
