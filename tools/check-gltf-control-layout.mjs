// Load the shipped interchange file, read real Object3D parents/world matrices and edit each free IK controller independently.
import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';
const [root,rigPath,docPath]=process.argv.slice(2);const url=p=>pathToFileURL(path.resolve(root,p)).href;
const {GLTFLoader}=await import(url('examples/jsm/loaders/GLTFLoader.js'));
const {Vector3}=await import(url('build/three.module.js'));const noFetch=[];
globalThis.fetch=(...args)=>{noFetch.push(args);throw Error('this node-only glTF must have zero external requests')};
const rig=JSON.parse(fs.readFileSync(rigPath));const {scene}=await new GLTFLoader().parseAsync(fs.readFileSync(docPath,'utf8'),'');
const ordered=rig.nodes.map(n=>{const o=scene.getObjectByName(n.id);if(!o||o.userData.stableId!==n.id)throw Error('lost stable ID');return o});
const world=o=>o.getWorldPosition(new Vector3());let maxDiff=0,moves=0;const edges=[];
for(let i=0;i<ordered.length;i++){const o=ordered[i];maxDiff=Math.max(maxDiff,world(o).distanceTo(new Vector3(...rig.nodes[i].world)));if(o.userData.role==='deform'&&o.parent.userData.role==='deform')edges.push([o.userData.stableId,o.parent.userData.stableId]);}
if(maxDiff>1e-6)throw Error('lost transform');
for(const c of ordered.filter(o=>o.userData.role==='control')){
 if(c.parent.userData.role!=='virtualRoot'||!ordered.some(o=>o.name===c.userData.targetFor&&o.userData.role==='deform'))throw Error('wrong control parent or target');
 const before=ordered.map(o=>world(o));const old=c.position.clone();c.position.add(new Vector3(.071,-.023,.043));scene.updateMatrixWorld(true);
 for(let i=0;i<ordered.length;i++)if(ordered[i]!==c&&world(ordered[i]).distanceTo(before[i])>1e-9)throw Error('moving IK target implicitly parented a different joint');
 c.position.copy(old);scene.updateMatrixWorld(true);moves++;
}
console.log(JSON.stringify({nodes:ordered.length,independentControls:moves,deformEdges:edges,worldReadbackMaxError:maxDiff,textureOrNetworkRequests:noFetch.length}));
