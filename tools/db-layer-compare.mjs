// Compare both shipped sampler policies with vendor live translations and independently composed hierarchy.
import {readFileSync,writeFileSync} from 'node:fs';import {layerBudget} from '../adapters/web/dist/property-tracks.js';
const [program,oracle,out,mode]=process.argv.slice(2),doc=JSON.parse(readFileSync(program)),src=JSON.parse(readFileSync(oracle));
const {dragonBonesLayerBudget}=await import('../adapters/web/dist/dragonbones-layers.js');const res=[];
for(const row of src.rows){
 const input=doc.rows.find(x=>x.scene===row.scene&&x.t===row.t);let tree={},errors=[],max=0;const trace={};
 for (const bone of doc.bones){
  const key=bone.name,units=input.layers.filter(l=>l.values[key]&&(!l.mask||l.mask.includes(key))).map(l=>({...l,values:{x:l.values[key][0],y:l.values[key][1]}}));
  const generic=()=>layerBudget({x:0,y:0},units.map(l=>({...l,mask:undefined})).sort((a,b)=>b.level-a.level)).out;
  const selected=mode==='generic'?{values:generic(),trace:[]}:dragonBonesLayerBudget(units,['x','y']);
  const {x,y}=selected.values,got=[x,y],expected=row.bones[key].delta;trace[key]=selected.trace;
  const th=bone.angle*Math.PI/180,cs=Math.cos(th),sn=Math.sin(th),m=[cs,sn,-sn,cs,bone.x+x,bone.y+y],p=tree[bone.parent]||[1,0,0,1,0,0];
  const w=[p[0]*m[0]+p[2]*m[1],p[1]*m[0]+p[3]*m[1],p[0]*m[2]+p[2]*m[3],p[1]*m[2]+p[3]*m[3],p[0]*m[4]+p[2]*m[5]+p[4],p[1]*m[4]+p[3]*m[5]+p[5]];tree[key]=w;
  const v=Math.max(...got.map((v,i)=>Math.abs(v-expected[i])),...w.map((v,i)=>Math.abs(v-row.bones[key].world[i])));
  max=Math.max(max,v);if(v>1e-8)errors.push(key);
 }
 res.push({scene:row.scene,t:row.t,max,errors,trace});
}
const result={mode,source:src.source,count:res.length,failed:res.filter(r=>r.errors.length).length,maxError:Math.max(...res.map(r=>r.max)),rows:res};
writeFileSync(out,JSON.stringify(result,null,2)+'\n');console.log(result.count,result.failed,result.maxError);if(result.failed)process.exitCode=1;
