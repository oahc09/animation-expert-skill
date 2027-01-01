import {TimelineSampler} from './property-tracks.js';
/** World is right-handed and Y-up, camera looks along frame.forward. Distances in metres; FOV in radians. */
export type V3=[number,number,number];export type Wall={lo:V3,hi:V3};
export const add=(a:V3,b:V3):V3=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],sub=(a:V3,b:V3):V3=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
export const mul=(v:V3,t:number):V3=>[v[0]*t,v[1]*t,v[2]*t];
const dot=(a:V3,b:V3)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],len=(v:V3)=>Math.hypot(...v),unit=(v:V3):V3=>{const l=len(v);if(l<1e-10)throw Error('undefined unit vector');return mul(v,1/l);};
const cross=(a:V3,b:V3):V3=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const finite=(v:V3)=>v.length===3&&v.every(Number.isFinite);
export const wrap=(s:number)=>((s%1)+1)%1;
export function shortest(a:number,b:number,previous=1){let x=wrap(b-a+.5)-.5;if(Math.abs(Math.abs(x)-.5)<1e-12)x=previous<0?-.5:.5;return x;}
export class Rail {
 static live=0;private map:Float64Array|null=null;private radius=3;generation=0;
 constructor(r=3){this.edit(r);Rail.live++;}
 edit(r:number){if(!Number.isFinite(r)||r<.1||this.generation&&!this.map)throw Error('invalid or disposed rail');this.radius=r;const m=new Float64Array(2049);let prev=this.atAngle(0);
 for(let i=1;i<m.length;i++){const now=this.atAngle(2*Math.PI*i/2048);m[i]=m[i-1]+len(sub(now,prev));prev=now;}this.map=m;this.generation++;}
 private atAngle(t:number):V3{return [this.radius*Math.sin(t),.56+.28*Math.sin(2*t),3.6*Math.cos(t)];}
 point(s:number):V3{const m=this.map;if(!m)throw Error('disposed rail');const t=wrap(s)*m[m.length-1];let a=0,b=m.length-1;
 while(b-a>1){const k=(a+b)>>1;if(m[k]<=t)a=k;else b=k;}return this.atAngle((a+(t-m[a])/(m[b]-m[a]))/2048*2*Math.PI);}
 dispose(){if(this.map){this.map=null;Rail.live--;}}
}
export function swept(a:V3,b:V3,w:Wall,pad=.08):number|null{let entry=0,end=1;
 for(let i=0;i<3;i++){if(!Number.isFinite(w.lo[i]+w.hi[i])||w.lo[i]>w.hi[i])throw Error('invalid obstacle');const lo=w.lo[i]-pad,hi=w.hi[i]+pad,d=b[i]-a[i];
 if(Math.abs(d)<1e-12){if(a[i]<lo||a[i]>hi)return null;}else{const t0=(lo-a[i])/d,t1=(hi-a[i])/d;entry=Math.max(entry,Math.min(t0,t1));end=Math.min(end,Math.max(t0,t1));if(entry>end)return null;}}return entry;}
export type Camera={eye:V3,right:V3,up:V3,forward:V3,focus:number,fov:number,velocity:V3,boom:number,hit:number|null};
type Input={dt:number,phase:number,look:V3,offset?:V3,cut?:boolean,walls?:Wall[],fov:number,focus:number,shake?:number,shakeClock?:number,dolly?:number,reducedMotion?:boolean};
export class Director {
 private old:Camera|null=null;private phase:number|null=null;private dir=1;
 constructor(readonly rail:Rail,readonly damp=.16){if(!(damp>0))throw Error('positive damping required');}
 step(i:Input):Camera{if(!finite(i.look)||!(i.dt>0&&i.dt<=1)||!(i.fov>.1&&i.fov<2.9)||!(i.focus>0)||!Number.isFinite(i.phase))throw Error('invalid frame');
 const cut=!!i.cut||this.old===null,prev=this.old,k=1-Math.exp(-i.dt/this.damp);
 const d=this.phase===null?0:shortest(this.phase,i.phase,this.dir);if(Math.abs(d)>1e-8)this.dir=Math.sign(d);
 this.phase=cut?wrap(i.phase):wrap(this.phase!+d*k);const raw=mul(i.offset??this.rail.point(this.phase),i.dolly??1);
 if(!finite(raw)||len(raw)<1e-4)throw Error('degenerate camera boom');
 const pulses=(i.reducedMotion?0:i.shake??0),time=i.shakeClock??0;
 // Resolve collision on the complete desired boom INCLUDING jitter, not just the underlying clean trajectory.
 const off=add(raw,[pulses*Math.sin(19*time),pulses*Math.cos(13*time),pulses*.4*Math.sin(7*time)]);
 const hit=(i.walls??[]).map(w=>swept(i.look,add(i.look,off),w)).filter((x):x is number=>x!==null).reduce<number|null>((a,x)=>a===null?x:Math.min(a,x),null);
 if(hit!==null&&hit*len(off)<=.02)throw Error('no safe camera segment: subject inside padded obstacle');
 const limit=hit===null?1:Math.max(.001,hit-.012/len(off)),boom=Math.min(limit,cut?1:prev!.boom+(1-prev!.boom)*k);
 const eye=add(i.look,mul(off,boom)),forward=unit(sub(i.look,eye));let right=cross(forward,[0,1,0]);
 if(len(right)<1e-5){const hint=prev&&!cut?prev.right:Math.abs(forward[0])<.9?[1,0,0] as V3:[0,0,1] as V3;right=sub(hint,mul(forward,dot(hint,forward)));}
 right=unit(right);const up=unit(cross(right,forward)),velocity=cut?[0,0,0] as V3:mul(sub(eye,prev!.eye),1/i.dt);
 const out={eye,right,up,forward,velocity,boom,hit,focus:i.focus,fov:i.fov};this.old=out;return out;}
 reset(){this.old=null;this.phase=null;this.dir=1;}
}
export function project(p:V3,c:Camera,aspect:number){const v=sub(p,c.eye),z=dot(v,c.forward);if(z<=.001)throw Error('behind camera');const h=Math.tan(c.fov*.5);return [(.5+.5*dot(v,c.right)/(z*h*aspect)),(.5-.5*dot(v,c.up)/(z*h)),z];}

type LensKey={us:number,value:number};
export class LensTimeline{
 private tracks:TimelineSampler[];
 constructor(fov:LensKey[],focus:LensKey[],dolly:LensKey[]){
  this.tracks=[fov,focus,dolly].map((keys,j)=>{
   if(!keys.length||keys[0].us!==0||keys.some(k=>!Number.isSafeInteger(k.us)||k.us<0||!Number.isFinite(k.value)||k.value<=0||j===0&&k.value>=2.9))throw Error('invalid optical track');
   return new TimelineSampler(keys.map(k=>({t:BigInt(k.us),v:k.value})));});
 }
 at(us:number){if(!Number.isSafeInteger(us))throw Error('absolute integer-microsecond time required');const a=this.tracks.map(t=>t.sample(BigInt(us),true));return {fov:a[0],focus:a[1],dolly:a[2]};}
}
/** 2-D translation on a fixed front-facing plane; depth is measured along camera forward. */
export function parallaxPanPx(panMetres:number,depthMetres:number,fovY:number,heightPx:number){
 if(![panMetres,depthMetres,fovY,heightPx].every(Number.isFinite)||depthMetres<=0||fovY<=0||fovY>=Math.PI||heightPx<=0)throw Error('invalid plane projection');
 return -panMetres*heightPx/(2*depthMetres*Math.tan(fovY/2));
}

/** Enclose finite 3-D joint markers after collision retracts the camera. Never claim success for unframeable targets. */
export function fitSubjects(c:Camera,subjects:V3[],aspect:number,edge=.09,radius=.075,cap=2.35){
 if(!subjects.length||!(aspect>0)||edge<0||edge>=.5||radius<0)throw Error('invalid subject bounds');let tangent=0;
 for(const point of subjects){const v=sub(point,c.eye),z=dot(v,c.forward)-radius;if(z<=.005)return {fov:c.fov,within:false};
  tangent=Math.max(tangent,(Math.abs(dot(v,c.right))+radius)/(aspect*z*(1-2*edge)),(Math.abs(dot(v,c.up))+radius)/(z*(1-2*edge)));}
 const need=Math.max(c.fov,2*Math.atan(tangent));return {fov:Math.min(need,cap),within:need<=cap};
}
