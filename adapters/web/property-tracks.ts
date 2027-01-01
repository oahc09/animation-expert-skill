import {Timeline} from './timeline.js';
type Bezier=readonly [number,number,number,number];
type K={t:bigint,v:number,curve?:"step"|"linear"|Bezier};
function value(a:number,b:number,t:number){const v=1-t;return 3*v*v*t*a+3*v*t*t*b+t*t*t;}
function ease(curve:Bezier,x:number){
 let lo=0,hi=1;
 for(let k=0;k<48;k++){let u=(lo+hi)/2;if(value(curve[0],curve[2],u)<x)lo=u;else hi=u;}
 return value(curve[1],curve[3],(lo+hi)/2);
}
class Index{
 private i=0;private last?:bigint;
 constructor(readonly t:readonly bigint[]){if(!t.length||t.some((v,i)=>i>0&&v<=t[i-1]))throw Error('strict keys');}
 at(x:bigint,seek=false){if(this.last===undefined||x<this.last||seek){
  let a=0,b=this.t.length;while(a<b){const k=(a+b)>>>1;if(this.t[k]<=x)a=k+1;else b=k;}this.i=Math.max(0,a-1);
 }else while(this.i+1<this.t.length&&this.t[this.i+1]<=x)++this.i;
 this.last=x;return this.i;}
}
export class TimelineSampler{
 private index:Index;private keys:K[];
 constructor(keys:readonly K[]){this.keys=keys.map(k=>({...k,curve:Array.isArray(k.curve)?[...k.curve] as unknown as Bezier:k.curve}));
 this.index=new Index(this.keys.map(k=>k.t));for(const k of this.keys){
  if(!Number.isFinite(k.v))throw Error('bad value');
  const c=k.curve;if(c!==undefined&&c!=='linear'&&c!=='step'&&(!Array.isArray(c)||c.length!==4||!c.every(Number.isFinite)||c[0]<0||c[0]>1||c[2]<0||c[2]>1))throw Error('bad easing');}}
 sample(t:bigint,seek=false){const i=this.index.at(t,seek),a=this.keys[i],b=this.keys[i+1];if(!b||t<=a.t||a.curve==='step')return a.v;
  const u=Number(t-a.t)/Number(b.t-a.t),k=a.curve&&a.curve!=='linear'?ease(a.curve,u):u;return a.v+(b.v-a.v)*k;}
}
export class AttachmentTrack{
 private i:Index;private names:readonly (string|null)[];
 constructor(k:readonly {t:bigint,name:string|null}[]){this.i=new Index(k.map(v=>v.t));this.names=k.map(v=>v.name);}
 sample(t:bigint,seek=false){const i=this.i.at(t,seek);return t<this.i.t[0]?null:this.names[i];}
}
export class EventCursor{
 constructor(readonly timeline:Timeline,private t:bigint,readonly reverse=true){}
 seek(t:bigint){this.t=t;}
 advance(t:bigint,limit=256){if(!Number.isSafeInteger(limit)||limit<0)throw Error('event budget');const before=this.t;
  const result=(!this.reverse&&t<before)?{hits:[] as bigint[],total:0n,merged:false}:this.timeline.events(before,t,limit);this.t=t;return result;}
}
export type Layer={id:string,weight:number,values:Readonly<Record<string,number>>,mask?:readonly string[],add?:boolean};
export type Write={layer:string,key:string,kind:'first'|'cover'|'add'|'rest'|'hold'|'release',weight:number};
export function layerBudget(rest:Readonly<Record<string,number>>,layers:readonly Layer[]){
 const out:Record<string,number>=Object.create(null),trace:Write[]=[];
 for(const l of layers)if(!Number.isFinite(l.weight)||l.weight<0||l.weight>1||Object.values(l.values).some(x=>!Number.isFinite(x)))throw Error('bad layer');
 for(const [key,base] of Object.entries(rest)){if(!Number.isFinite(base))throw Error('bad rest');let left=1,v=0,seen=false;
  const eligible=(l:Layer)=>Object.prototype.hasOwnProperty.call(l.values,key)&&(!l.mask||l.mask.includes(key));
  for(const l of layers){if(l.add||!eligible(l)||l.weight===0)continue;const w=left*l.weight;
   trace.push({layer:l.id,key,kind:seen?'cover':'first',weight:w});v+=w*l.values[key];left-=w;seen=true;}
  trace.push({layer:'rest',key,kind:'rest',weight:left});v+=left*base;
  for(const l of layers){if(!l.add||!eligible(l)||l.weight===0)continue;v+=l.weight*l.values[key];trace.push({layer:l.id,key,kind:'add',weight:l.weight});}out[key]=v;
 }
 return {out,trace};
}
type Sample={x:number,v:number};type Pose=Record<string,Sample>;
const cp=(p:Pose):Pose=>Object.fromEntries(Object.entries(p).map(([k,v])=>[k,{...v}]));
// Owned interrupted transition: cubic Hermite joins the actual incoming x/v to
// the target's declared endpoint x/v. Missing keyed channels explicitly hold/release.
export class TrackMixer{
 private start=0;private span=0;private src:Pose;private dst:Pose;
 constructor(readonly rest:Record<string,number>){if(Object.values(rest).some(n=>!Number.isFinite(n)))throw Error('rest');
 this.src=Object.fromEntries(Object.entries(rest).map(([k,x])=>[k,{x,v:0}]));this.dst=cp(this.src);}
 at(t:number):Pose{if(!Number.isFinite(t)||t<this.start)throw Error('restore before seek');
 const sec=this.span,u=sec===0?1:Math.min(1,(t-this.start)/sec);
 const r:Pose=Object.create(null);for(const [k,b] of Object.entries(this.dst)){const a=this.src[k];if(u===1){r[k]={x:b.x+(t-this.start-sec)*b.v,v:b.v};continue;}
 const A=2*u**3-3*u**2+1,B=u**3-2*u**2+u,C=1-A,D=u**3-u**2;
 r[k]={x:A*a.x+B*sec*a.v+C*b.x+D*sec*b.v,v:(6*u*u-6*u)*(a.x-b.x)/sec+(3*u*u-4*u+1)*a.v+(3*u*u-2*u)*b.v};}return r;}
 transition(t:number,duration:number,dst:Pose,missing:'hold'|'release'='hold'){
  if(!Number.isFinite(duration)||duration<0||Object.values(dst).some(s=>!Number.isFinite(s.x)||!Number.isFinite(s.v))||
     Object.keys(dst).some(k=>!Object.prototype.hasOwnProperty.call(this.rest,k)))throw Error('bad transition');
  const a=this.at(t),b=cp(a),trace:Write[]=[];for(const k of Object.keys(a)){const value=dst[k];b[k]=value?{...value}:missing==='hold'?{x:a[k].x,v:0}:{x:this.rest[k],v:0};
    trace.push({key:k,kind:value?'cover':missing,layer:'transition',weight:1});}
  this.src=a;this.dst=b;this.start=t;this.span=duration;return trace;
 }
}
export function resolveSettled(start:string,next:(name:string)=>string|null){
 const path=[start];for(let i=0;i<=16;++i){const n=next(path[path.length-1]);if(n===null)return path;
 if(i===16||path.includes(n))throw Error('non-settling state path: '+[...path,n].join(' -> '));path.push(n);}throw Error('unreachable');}
