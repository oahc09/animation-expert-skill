// Original host reference. Microseconds for scheduling, seconds for dynamics, pixels for geometry.
export class ClockMap {
    private parent=0n; private local=0n; private n=1n; private d=1n;
    revision=0;
    anchor(){return {parent:this.parent,local:this.local,revision:this.revision};}
    sample(parent: bigint): bigint {return this.local+(parent-this.parent)*this.n/this.d;}
    setRate(parent: bigint,n: bigint,d=1n) {
        if(d<=0n) throw new RangeError("rate denominator");
        this.local=this.sample(parent);this.parent=parent;this.n=n;this.d=d;++this.revision;
    }
    seek(parent:bigint,local:bigint) {this.parent=parent;this.local=local;++this.revision;}
}

export type Task={id:string;duration:bigint;after?:string[];writes?:string[];offset?:bigint};
type Span={id:string;start:bigint;end:bigint;writes:string[]};
export function compile(tasks:Task[]):Span[] {
    const defs=new Map(tasks.map(t=>[t.id,t])), visiting:string[]=[],compiled=new Map<string,Span>();
    if(defs.size!==tasks.length) throw new RangeError("duplicate task");
    function visit(id:string):Span {
        const cached=compiled.get(id);if(cached)return cached;
        const k=visiting.indexOf(id);if(k>=0)throw new RangeError("cycle: "+visiting.slice(k).concat(id).join(" -> "));
        const t=defs.get(id);if(!t)throw new RangeError("unknown dependency "+id);
        if(!id || t.duration<0n || (t.offset??0n)<0n)throw new RangeError("invalid task "+id);
        visiting.push(id);let ready=0n;
        for(const p of t.after??[]){const end=visit(p).end;if(end>ready)ready=end;}
        visiting.pop();
        const start=ready+(t.offset??0n), span={id,start,end:start+t.duration,writes:t.writes?.slice()??[]};
        if(new Set(span.writes).size!==span.writes.length)throw new RangeError("duplicate writer in "+id);
        compiled.set(id,span);return span;
    }
    for(const t of tasks)visit(t.id);
    const spans=[...compiled.values()];
    for(let i=0;i<spans.length;++i)for(const b of spans.slice(i+1)){
        const a=spans[i];if(a.start<b.end&&b.start<a.end&&a.end>a.start&&b.end>b.start&&a.writes.some(w=>b.writes.includes(w)))
            throw new RangeError("overlapping property writers: "+a.id+" and "+b.id);
    }
    return spans;
}
export function stagger(durations:bigint[],gap:bigint,waitAfterLast=false) {
    if(gap<0n||durations.some(d=>d<0n))throw new RangeError("negative duration");
    return durations.reduce((end,d,i)=>{const v=BigInt(i)*gap+d;return v>end?v:end;},waitAfterLast?BigInt(durations.length)*gap:0n);
}

export type Sample={x:number;v:number;a:number};
export class Quintic {
    private c:number[];
    constructor(readonly seconds:number,from:Sample,to:Sample) {
        if(!(seconds>0)||![seconds,...Object.values(from),...Object.values(to)].every(Number.isFinite))throw new RangeError("time or endpoint");
        const t=seconds,c0=from.x,c1=from.v*t,c2=from.a*t*t/2;
        const p=to.x-c0-c1-c2,v=to.v*t-c1-2*c2,a=to.a*t*t-2*c2;
        this.c=[c0,c1,c2,10*p-4*v+a/2,-15*p+7*v-a,6*p-3*v+a/2];
    }
    positiveThroughout() {
        const [a,b,c,d,e,f]=this.c;
        return [a,a+b/5,a+2*b/5+c/10,a+3*b/5+3*c/10+d/10,
                a+4*b/5+3*c/5+2*d/5+e/5,a+b+c+d+e+f].every(x=>x>0);
    }
    sample(t:number):Sample&{jerk:number} {
        if(!Number.isFinite(t))throw new RangeError("time");
        const u=Math.max(0,Math.min(1,t/this.seconds)),[a,b,c,d,e,f]=this.c,T=this.seconds;
        return {x:a+u*(b+u*(c+u*(d+u*(e+u*f)))),v:(b+u*(2*c+u*(3*d+u*(4*e+u*5*f))))/T,
                a:(2*c+u*(6*d+u*(12*e+u*20*f)))/(T*T),jerk:(6*d+u*(24*e+u*60*f))/(T**3)};
    }
}
export function spring(x:number,v:number,target:number,omega:number,zeta:number,t:number) {
    if(![x,v,target,omega,zeta,t].every(Number.isFinite)||omega<=0||zeta<0||t<0)throw new RangeError("spring input");
    const a=omega*zeta,y=x-target;
    let c:number,s:number;
    if(zeta>1){
        const b=omega*Math.sqrt((zeta-1)*(zeta+1)),slow=Math.exp(-omega*omega/(a+b)*t);
        c=slow*(1+Math.exp(-2*b*t))/2;s=slow*(-Math.expm1(-2*b*t))/(2*b);
    }else{
        const b=omega*Math.sqrt((1-zeta)*(1+zeta)),d=Math.exp(-a*t);
        c=d*Math.cos(b*t);s=d*(b===0?t:Math.sin(b*t)/b);
    }
    return {x:target+y*c+(v+a*y)*s,v:v*c-(a*v+omega*omega*y)*s};
}

export type Rect={x:number;y:number;w:number;h:number};
function valid(r:Rect){if(![r.x,r.y,r.w,r.h].every(Number.isFinite)||r.w<=0||r.h<=0)throw new RangeError("layout pending");}
export function flip(from:Rect,to:Rect) {
    valid(from);valid(to);
    return {scaleX:from.w/to.w,scaleY:from.h/to.h,translateX:from.x-to.x,translateY:from.y-to.y,origin:"top-left" as const};
}
export function rectFromAnchor(center:number,y:number,w:number,h:number,anchor:0|0.5|1):Rect {
    if(![0,.5,1].includes(anchor))throw new RangeError("anchor");
    const r={x:center-w/2,y:y-anchor*h,w,h};valid(r);return r;
}
// One owner per presentation sample. Readiness is independent from animation terminal state.
const fields=["x","y","w","h"] as const;
export class WindowTransition {
    private readonly origin:Rect;
    private curves:Quintic[]; private at=0; private duration:number;
    private goal:"complete"|"cancel"="complete";
    terminal:"complete"|"cancel"|null=null;
    epoch=1; realReady=false;
    constructor(from:Rect,to:Rect,seconds:number) {
        valid(from);valid(to);this.origin={...from};this.duration=seconds;
        this.curves=fields.map(k=>new Quintic(seconds,{x:from[k],v:0,a:0},{x:to[k],v:0,a:0}));
    }
    snapshot(t:number) {
        const dt=Math.max(0,t-this.at), values=this.curves.map(c=>c.sample(dt));
        const r=Object.fromEntries(fields.map((k,i)=>[k,values[i].x])) as Rect;
        valid(r);return {rect:r,values,owner:this.realReady&&this.goal==="complete"?"window":"proxy",epoch:this.epoch,terminal:this.terminal};
    }
    retarget(t:number,to:Rect,seconds:number,goal:"complete"|"cancel"="complete",awaitNewContent=false) {
        if(this.terminal!==null||t<this.at)throw new RangeError("transition terminal or stale time");
        const target=goal==="cancel"?this.origin:to; valid(target);
        const previous=this.snapshot(t);
        const next=fields.map((k,i)=>new Quintic(seconds,previous.values[i],{x:target[k],v:0,a:0}));
        // Continuity-safe extents; an infeasible retarget must be rejected, not clamped through zero.
        for(const k of [2,3])if(!next[k].positiveThroughout())throw new RangeError("infeasible extent retarget");
        this.curves=next;this.at=t;this.duration=seconds;
        this.goal=goal;if(awaitNewContent)this.realReady=false;++this.epoch;return this.epoch;
    }
    ready(epoch:number){if(epoch!==this.epoch||this.goal==="cancel")return false;this.realReady=true;return true;}
    finish(t:number,epoch:number) {
        if(!Number.isFinite(t)||epoch!==this.epoch||this.terminal||t<this.at+this.duration)return null;
        this.terminal=this.goal;return this.terminal;
    }
}
