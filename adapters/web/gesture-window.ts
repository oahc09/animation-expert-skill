import {Quintic,WindowTransition,Rect} from './transitions.js';
type Kind='icon'|'notification';type Anchor=0|.5|1;
const mix=(a:number,b:number,t:number)=>a+(b-a)*t;
export class GestureDriver {
 readonly from:Rect;readonly startRadius:number;readonly base:WindowTransition;
 private target:Rect;private finger=false;private radius:Quintic;private radiusAt=0;
 private goal=1;private fingerStart=0;private baseProgress=0;
 private progress:Quintic;private progressAt=0;
 constructor(readonly kind:Kind,readonly w:number,readonly h:number,readonly anchor:Anchor){
  this.from=kind==='icon'?{x:20,y:h-66,w:48,h:48}:{x:16,y:18,w:w-32,h:48};
  this.target=kind==='icon'?{x:12,y:10,w:w-24,h:h-20}:{x:16,y:18,w:w-32,h:h*.68};this.startRadius=kind==='icon'?15:22;
  this.base=new WindowTransition(this.from,this.target,1);this.progress=new Quintic(1,{x:0,v:0,a:0},{x:1,v:0,a:0});
  this.radius=new Quintic(1,{x:this.startRadius,v:0,a:0},{x:8,v:0,a:0});
 }
 frame(t:number){const s=this.base.snapshot(t),r=this.radius.sample(Math.max(0,t-this.radiusAt));return {...s,radius:r.x,radiusVelocity:r.v,
   progress:this.progress.sample(Math.max(0,t-this.progressAt)).x,driver:this.finger?'gesture':'spring'};}
 down(t:number,x:number){if(!Number.isFinite(x)||this.base.terminal)return false;
  this.baseProgress=this.frame(t).progress;this.fingerStart=x;this.finger=true;return true;}
 private rectAt(p:number):Rect{
  const a=this.anchor,from=this.from,to=this.target;
  const w=mix(from.w,to.w,p),h=mix(from.h,to.h,p),cx=mix(from.x+from.w/2,to.x+to.w/2,p),y=mix(from.y+a*from.h,to.y+a*to.h,p);
  return{x:cx-w/2,y:y-a*h,w,h};
 }
 private aim(t:number,p:number,seconds:number,cancel=false,awaitNewContent=false){
  const rs=this.radius.sample(Math.max(0,t-this.radiusAt)),ps=this.progress.sample(Math.max(0,t-this.progressAt));
  const r=new Quintic(seconds,rs,{x:mix(this.startRadius,8,p),v:0,a:0}),q=new Quintic(seconds,ps,{x:p,v:0,a:0});
  const epoch=this.base.retarget(t,this.rectAt(p),seconds,cancel?'cancel':'complete',awaitNewContent);
  this.radius=r;this.radiusAt=t;this.progress=q;this.progressAt=t;this.goal=p;return epoch;
 }
 move(t:number,x:number){if(!this.finger||!Number.isFinite(x))return false;
  const p=Math.max(0,Math.min(1,this.baseProgress+(x-this.fingerStart)/(this.w*.75)));
  return this.aim(t,p,.12);}
 raise(t:number,finish:boolean){if(!this.finger)return false;this.finger=false;return this.aim(t,finish?1:0,.28,!finish);}
 resize(t:number,w:number,h:number){
  if(w<=0||h<=0||!Number.isFinite(w+h))return false;
  const old=this.target;this.target={...old,w,h};try{return this.aim(t,this.goal,.24,false,true);}catch(err){this.target=old;throw err;}
 }
}
