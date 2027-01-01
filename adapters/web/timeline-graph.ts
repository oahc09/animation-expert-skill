import {ClockMap,Task,compile} from './transitions.js';
import {TimelineSampler} from './property-tracks.js';
type Track={property:string;sampler:TimelineSampler};
type Child={graph:TimelineGraph;origin:bigint;rateN:bigint;rateD:bigint};
export type Cue=Task&{gate?:string;track?:Track;child?:Child};
type Phase='ready'|'start'|'end';
type Mark={at:bigint;id:string;action:Phase};
type Row={cue:Cue;ready:bigint;start:bigint;end:bigint};
const cmp=(a:bigint,b:bigint)=>a<b?-1:a>b?1:0;
const ceil=(a:bigint,b:bigint)=>{if(b<=0n)throw Error('denominator');return a>=0n?(a+b-1n)/b:a/b;};
const local=(c:Child,elapsed:bigint)=>c.origin+elapsed*c.rateN/c.rateD;

export class TimelineGraph {
 readonly claims:Set<string>;readonly cues:Cue[];private ordered:string[];
 private clocks=new Map<string,bigint>();
 constructor(cues:Cue[]){
  this.cues=cues.map(c=>({...c,after:c.after?.slice(),writes:[...(c.writes??[]),...(c.track?[c.track.property]:[]),...(c.child?c.child.graph.claims:[])]}));
  if(this.cues.some(c=>c.child&&(c.track||c.child.rateD<=0n)))throw Error('invalid child mapping');
  // Existing compiler validates unknown dependencies / writers / full cycle paths.
  this.ordered=compile(this.cues).map(s=>s.id);this.claims=new Set(this.cues.flatMap(c=>c.writes??[]));
 }
 allResolved():boolean{return this.rows().length===this.cues.length&&this.cues.every(c=>!c.child||c.child.graph.allResolved());}
 signal(name:string,at:bigint){if(at<0n||this.clocks.has(name)||!this.cues.some(c=>c.gate===name))throw Error('invalid/repeated barrier');this.clocks.set(name,at);try{this.rows();}catch(err){this.clocks.delete(name);throw err;}}
 rows():Row[]{
  const byId=new Map(this.cues.map(c=>[c.id,c]));const result=new Map<string,Row>();
  for(const id of this.ordered){const cue=byId.get(id)!;let ready=0n;
   if(cue.gate){const point=this.clocks.get(cue.gate);if(point===undefined)continue;ready=point;}
   let blocked=false;for(const p of cue.after??[]){const parent=result.get(p);if(!parent){blocked=true;break;}if(parent.end>ready)ready=parent.end;}
   if(blocked)continue;const start=ready+(cue.offset??0n);result.set(id,{cue,ready,start,end:start+cue.duration});}
  const rows=[...result.values()];
  // A released external barrier can move a writer ON TOP OF a formerly disjoint writer.
  for(let i=0;i<rows.length;i++)for(const b of rows.slice(i+1)){const a=rows[i];if(a.start<b.end&&b.start<a.end&&
    a.end>a.start&&b.end>b.start&&a.cue.writes?.some(w=>b.cue.writes?.includes(w)))throw Error('live overlapping writers '+a.cue.id+' / '+b.cue.id);}
  return rows;
 }
 marks():Mark[]{const res:Mark[]=[];
  for(const {cue,ready,start,end} of this.rows()){
   const id=cue.id;res.push({id,at:ready,action:'ready'},{id,at:start,action:'start'});
   const c=cue.child;if(c&&c.rateN!==0n){const marks=c.graph.marks();if(c.rateN<0n)marks.reverse();
   for(const m of marks){
    const dir=c.rateN>0n?1n:-1n;
    // ceil((child-origin)*D/N) must round ONCE, not once before multiplying.
    const us=ceil((m.at-c.origin)*dir*c.rateD,c.rateN*dir);
    if(us<0n||us>cue.duration)continue;
    const action=c.rateN<0n?(m.action==='start'?'end':m.action==='end'?'start':'ready'):m.action;
    res.push({id:id+'/'+m.id,at:start+us,action});}}
   res.push({id,at:end,action:'end'});}
  // Stable topological insertion: prerequisite ends before dependent ready/start at the same time.
  return res.sort((a,b)=>cmp(a.at,b.at));}
 sample(t:bigint,base:Readonly<Record<string,number>>={}){
  const result={...base};const rows=this.rows().sort((a,b)=>cmp(a.start,b.start)||this.ordered.indexOf(a.cue.id)-this.ordered.indexOf(b.cue.id));
  for(const {cue,start,end} of rows){if(t<start)continue;const elapsed=(t>end?end:t)-start;
   if(cue.track)result[cue.track.property]=cue.track.sampler.sample(elapsed,true);
   if(cue.child)Object.assign(result,cue.child.graph.sample(local(cue.child,elapsed)));}
  return result;
 }
}
/** Immutable graph, reversible sampling. The runner owns terminal state and an exact clock. */
export class GraphRunner {
 private last=-1n;private revision:number;private terminal:'cancel'|'complete'|null=null;
 private origin:Record<string,number>;constructor(readonly graph:TimelineGraph,readonly clock:ClockMap,initial:Readonly<Record<string,number>>={}){
  this.revision=clock.revision;this.origin={...initial};}
 advance(parent:bigint){
  if(this.terminal)return {events:[],values:{...this.origin}};
  // Rebuild at the NEW anchor after seek/rate/reverse: no synthetic cross-seek events.
  if(this.clock.revision!==this.revision){this.last=this.clock.anchor().local;this.revision=this.clock.revision;}const t=this.clock.sample(parent),fw=t>=this.last;
  const marks=this.graph.marks();const list=fw?marks.filter(m=>this.last<m.at&&m.at<=t):marks.filter(m=>t<=m.at&&m.at<this.last).reverse();
  this.last=t;this.revision=this.clock.revision;return {events:list.map(m=>({...m,direction:fw?1:-1})),values:this.graph.sample(t,this.origin)};
 }
 reanchor(parent:bigint){this.last=this.clock.sample(parent);this.revision=this.clock.revision;}
 signal(name:string,parent:bigint){
  if(this.terminal)throw Error('terminal');const at=this.clock.sample(parent);
  const existing=new Set(this.graph.marks().map(m=>m.id+':'+m.action+':'+m.at));
  const prev=this.last,rev=this.revision;const prior=this.advance(parent);try{this.graph.signal(name,at);}catch(err){this.last=prev;this.revision=rev;throw err;}const fresh=this.graph.marks().filter(m=>m.at===at&&!existing.has(m.id+':'+m.action+':'+m.at));
  return {events:[...prior.events,...fresh.map(m=>({...m,direction:1}))],values:this.graph.sample(at,this.origin)};
 }
 cancel(parent:bigint){if(this.terminal)return null;this.advance(parent);this.terminal='cancel';const t=this.clock.sample(parent);
  const rows=this.graph.rows();return {terminal:this.terminal,values:{...this.origin},discarded:this.graph.cues.filter(c=>!rows.some(r=>r.cue.id===c.id&&r.end<=t)).map(c=>c.id)};}
 finish(parent:bigint){if(this.terminal)return null;const t=this.clock.sample(parent),rows=this.graph.rows();
  if(!this.graph.allResolved()||rows.some(r=>r.end>t))return null;
  const {values}=this.advance(parent);this.origin=values;this.terminal='complete';return {terminal:this.terminal,values};}
}
