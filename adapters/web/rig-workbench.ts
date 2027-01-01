/** Portable two-influence mesh authoring. Input geometry and weights come from animctl solve-weights. */
import {TimelineSampler} from './property-tracks.js';
export type Pair=[number,number]; type Tri=[number,number,number];type Key={us:number,v:number,curve?:[number,number,number,number]};
export type Project={format:'animation-rig-lab/1',name:string,sourceSHA256:string,vertices:Pair[],faces:Tri[],regions:string[],weights:number[],pivot:Pair,keys:Key[],durationUs:number,[extra:string]:unknown};
const copy=<T>(x:T):T=>JSON.parse(JSON.stringify(x));
const stable=(x:any):any=>!x||typeof x!=='object'?x:Array.isArray(x)?x.map(stable):Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])]));
export const encode=(d:Project)=>JSON.stringify(stable(d));
const num=(v:unknown,b=1e6)=>typeof v==='number'&&Number.isFinite(v)&&Math.abs(v)<=b;
const pair=(v:unknown):boolean=>Array.isArray(v)&&v.length===2&&v.every(x=>num(x));
export function read(s:string):Project{
 if(s.length>4e6)throw Error('project exceeds 4 MB');const d=JSON.parse(s);
 if(!d||d.format!=='animation-rig-lab/1'||typeof d.name!=='string'||typeof d.sourceSHA256!=='string'||!pair(d.pivot)||!Array.isArray(d.vertices)||!d.vertices.length||d.vertices.length>20000||!d.vertices.every(pair))throw Error('invalid editable mesh');
 if(!Array.isArray(d.faces)||!d.faces.length||d.faces.length>40000||!d.faces.every((f:unknown)=>Array.isArray(f)&&f.length===3&&new Set(f).size===3&&f.every(i=>Number.isInteger(i)&&i>=0&&i<d.vertices.length))||!Array.isArray(d.regions)||d.regions.length!==d.faces.length||!d.regions.every((p:unknown)=>typeof p==='string'))throw Error('invalid face / region');
 if(!Array.isArray(d.weights)||d.weights.length!==d.vertices.length||!d.weights.every((v:number)=>num(v)&&v>=0&&v<=1))throw Error('invalid paired weights');
 if(!Number.isSafeInteger(d.durationUs)||d.durationUs<=0||d.durationUs>1e9||!Array.isArray(d.keys)||d.keys.length<2||d.keys.length>4096||d.keys[0].us!==0||d.keys[d.keys.length-1].us!==d.durationUs)throw Error('bad clip duration');
 d.keys.forEach((k:Key,i:number)=>{if(!k||!Number.isSafeInteger(k.us)||i&&k.us<=d.keys[i-1].us||!num(k.v,360))throw Error('invalid angle key');});
 new TimelineSampler(d.keys.map((k:Key)=>({t:BigInt(k.us),v:k.v,curve:k.curve})));return d;
}
export const sampler=(d:Project)=>new TimelineSampler(d.keys.map(k=>({t:BigInt(k.us),v:k.v,curve:k.curve})));
export function pose(d:Project,us:number,track=sampler(d)):Pair[]{const a=track.sample(BigInt(Math.round(us)))*Math.PI/180,c=Math.cos(a),s=Math.sin(a);
 return d.vertices.map(([x,y],i)=>{const dx=x-d.pivot[0],dy=y-d.pivot[1],w=d.weights[i];return [x+w*((c-1)*dx-s*dy),y+w*(s*dx+(c-1)*dy)];});}
export function compare(a:Pair[],b:Pair[]){if(a.length!==b.length)throw Error('incompatible geometry');const e=a.map(([x,y],i)=>Math.hypot(x-b[i][0],y-b[i][1]));return {max:Math.max(...e),rms:Math.sqrt(e.reduce((s,v)=>s+v*v,0)/e.length),changed:e.filter(v=>v>1e-7).length};}
type Edit={key:string,gesture:string,at:number,before:string,after:string};
export class RigDesk{
 original:string;d:Project;revision=0;private undoList:Edit[]=[];private redoList:Edit[]=[];
 constructor(src:string){this.d=read(src);this.original=encode(this.d);}
 get count(){return this.undoList.length;} export(){return encode(this.d);}
 change(key:string,gesture:string,at:number,patch:(d:Project)=>void){
  if(!Number.isFinite(at)||at<0)throw Error('invalid edit time');const before=this.export(),next=copy(this.d);patch(next);const after=encode(read(encode(next)));if(before===after)return;
  const old=this.undoList[this.count-1];
  if(old&&!this.redoList.length&&key===old.key&&gesture===old.gesture&&at>=old.at&&at-old.at<500){old.after=after;old.at=at;}
  else this.undoList.push({key,gesture,at,before,after});this.redoList=[];this.d=next;this.revision++;
 }
 undo(){const u=this.undoList.pop();if(!u)return false;this.d=read(u.before);this.redoList.push(u);this.revision++;return true;}
 redo(){const u=this.redoList.pop();if(!u)return false;this.d=read(u.after);this.undoList.push(u);this.revision++;return true;}
 accept(ticket:number){return this.revision===ticket;}
}
export function prune(d:Project):number{let old=d.keys.length;for(let i=1;i<d.keys.length-1;){const [a,b,c]=d.keys.slice(i-1,i+2);
 if(!a.curve&&!b.curve&&Math.abs((c.v-a.v)*(b.us-a.us)-(b.v-a.v)*(c.us-a.us))<1e-10)d.keys.splice(i,1);else i++;}
 return old-d.keys.length;}
export function trajectory(d:Project,i:number,n=24){if(!Number.isInteger(i)||i<0||i>=d.weights.length)throw Error('invalid vertex');const tr=sampler(d);const path=Array.from({length:n+1},(_,j)=>pose(d,d.durationUs*j/n,tr)[i]);
 return {path,length:path.slice(1).reduce((s,[x,y],j)=>s+Math.hypot(x-path[j][0],y-path[j][1]),0)};}
export function profile(d:Project,repeats=7){const rows:number[]=[],tr=sampler(d);let sum=0;for(let j=0;j<repeats+1;j++){let t=performance.now();for(let i=0;i<90;i++)sum+=pose(d,d.durationUs*i/89,tr)[0][0];if(j)rows.push((performance.now()-t)/90);}
 rows.sort((a,b)=>a-b);return {p50:rows[Math.floor(rows.length*.5)],p95:rows[Math.floor(rows.length*.95)],frames:90*rows.length,checksum:sum};}
export function conversion(d:Project){return {target:'sampled-pose-stream/1',units:'source pixels (Y down)',omitted:['source rest rig','editable skin weights','curve controls','custom metadata'],frames:Array.from({length:25},(_,i)=>({us:Math.round(d.durationUs*i/24),vertices:pose(d,d.durationUs*i/24)}))};}

export function avSync(audioUs:bigint,videoFrame:bigint,fpsNum:bigint,fpsDen:bigint,thresholdUs:bigint,dragging=false){
 if(audioUs<0n||videoFrame<0n||fpsNum<1n||fpsDen<1n||thresholdUs<0n)throw Error('bad AV clock');
 const frameUs=videoFrame*1000000n*fpsDen/fpsNum,drift=audioUs-frameUs;
 const seek=!dragging&&(drift>thresholdUs||drift< -thresholdUs);
 return {driftUs:Number(drift),action:seek?'seek':'observe',targetFrame:Number(seek?audioUs*fpsNum/(1000000n*fpsDen):videoFrame)};
}
