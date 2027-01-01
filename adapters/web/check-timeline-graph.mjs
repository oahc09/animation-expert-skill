import assert from 'node:assert/strict';
import fs from 'node:fs';
import {ClockMap,compile,stagger} from './dist/transitions.js';
import {TimelineGraph,GraphRunner} from './dist/timeline-graph.js';
import {TimelineSampler} from './dist/property-tracks.js';
const ms=x=>BigInt(x)*1000n;
const track=(key,a,b,span)=>({property:key,sampler:new TimelineSampler([{t:0n,v:a},{t:span,v:b}])});
const leaf=(id,k,a,b,t,props={})=>({id,duration:ms(t),track:track(k,a,b,ms(t)),...props});
function sample(){return new TimelineGraph([leaf('blur','blur',0,16,100),leaf('scale','scale',1,6,100),
 {id:'frameReady',duration:0n,gate:'firstPixels'},leaf('show','opacity',0,1,40,{after:['blur','scale','frameReady']})]);}
const flat=rs=>rs.map(e=>[e.id,e.action,e.at.toString(),e.direction].join('/'));
const baseline={blur:0,scale:1,opacity:0};
let en,log;
for(const step of [1,7,16,50,120]){
 const map=new ClockMap(),g=sample(),r=new GraphRunner(g,map,baseline);let events=[];
 function run(a,b){for(let i=a;i<b;i+=step)events.push(...r.advance(ms(i)).events);events.push(...r.advance(ms(b)).events);}
 run(0,112);assert.equal(r.finish(ms(112)),null);const update=r.signal('firstPixels',ms(112));events.push(...update.events);run(112,170);
 let done=r.finish(ms(170));assert.equal(done.terminal,'complete');assert.equal(r.finish(ms(200)),null);assert.equal(r.cancel(ms(170)),null);
 assert.deepEqual(done.values,{blur:16,scale:6,opacity:1});const key=flat(events);assert.equal(new Set(key).size,key.length);
 if(en){assert.deepEqual(key,en);}else {en=key;log=events;}
}
assert.ok(en.indexOf('frameReady/end/112000/1')<en.indexOf('show/start/112000/1'));
const cancel=sample(),cr=new GraphRunner(cancel,new ClockMap(),baseline);cr.advance(ms(60));let rolled=cr.cancel(ms(60));
assert.deepEqual(rolled.values,baseline);assert.deepEqual(rolled.discarded,['blur','scale','frameReady','show']);assert.equal(cr.finish(ms(200)),null);assert.throws(()=>cr.signal('firstPixels',ms(80)),/terminal/);
const G=new TimelineGraph([leaf('childA','value',0,6,6),leaf('childB','other',10,12,2,{after:['childA']})]);
const parent=new TimelineGraph([{id:'back',duration:ms(12),offset:ms(3),child:{graph:G,origin:ms(8),rateN:-2n,rateD:3n}}]);
const ntrace=[...Array(13)].map((_,i)=>parent.sample(ms(3+i)));assert.equal(ntrace[0].value,6);assert.equal(ntrace[12].value,0);assert.ok(Math.abs(ntrace[6].value-4)<1e-8);
const pmarks=parent.marks().filter(m=>m.id.includes('/'));assert.ok(pmarks.some(e=>e.id==='back/childB'&&e.action==='start'&&e.at===ms(3)));
const subMicro=new TimelineGraph([{id:'gate',duration:1n}]);let micro=new TimelineGraph([{id:'g',duration:2n,child:{graph:subMicro,origin:0n,rateN:2n,rateD:3n}}]);
assert.ok(micro.marks().some(m=>m.id==='g/gate'&&m.action==='end'&&m.at===2n));
const rmap=new ClockMap(),rev=new GraphRunner(G,rmap),repeat=[];
rev.advance(0n);repeat.push(flat(rev.advance(ms(7)).events));
rmap.setRate(ms(7),-1n);repeat.push(flat(rev.advance(ms(14)).events));assert.ok(repeat[1].some(s=>s.endsWith('/-1')));assert.deepEqual(rev.advance(ms(14)).events,[]);
rmap.setRate(ms(14),0n);assert.deepEqual(rev.advance(ms(500)).events,[]);rmap.seek(ms(500),ms(7));assert.deepEqual(rev.advance(ms(500)).events,[]);
rmap.setRate(ms(500),1n);let mark=rev.advance(ms(501)).events;assert.deepEqual(flat(mark),['childB/end/8000/1']);
const p2l=new ClockMap(),m2p=new ClockMap(),big=2n**60n; m2p.seek(big,17n);m2p.setRate(big,1000n,1001n);p2l.seek(17n,400n);p2l.setRate(17n,-2n,3n);
const mapped=p2l.sample(m2p.sample(big+1001000n));assert.equal(mapped,400n-2000000n/3n);
const conflict=new TimelineGraph([leaf('one','alpha',0,1,10,{gate:'late'}),leaf('two','alpha',1,2,10,{offset:ms(15)})]);
assert.throws(()=>conflict.signal('late',ms(14)),/overlapping/);assert.equal(conflict.rows().length,1);conflict.signal('late',ms(26));assert.equal(conflict.rows().length,2);
let cycle='';try{compile([{id:'a',duration:1n,after:['b']},{id:'b',duration:1n,after:['c']},{id:'c',duration:1n,after:['a']}]);}catch(e){cycle=e.message;}assert.match(cycle,/a -> b -> c -> a/);
const durations={serial:compile([leaf('a','r',0,1,100),leaf('b','r',1,2,100,{after:['a']}),leaf('c','r',2,3,100,{after:['b']})]).at(-1).end,
 parallel:compile([leaf('a','p',0,1,100),leaf('b','q',1,2,100),leaf('c','r',2,3,100)]).at(-1).end,stagger:stagger([ms(100),ms(100),ms(100)],ms(25)),short:stagger([ms(10),ms(10),ms(10)],ms(25)),generator:stagger([ms(10),ms(10),ms(10)],ms(25),true)};
assert.deepEqual(Object.values(durations),[ms(300),ms(100),ms(150),ms(60),ms(75)]);
const report={sampleStepsMs:[1,7,16,50,120],completed:en,rollback:rolled,clockComposedAtBigEpoch:mapped,subclockReversed:pmarks,replaySegments:repeat,durationUs:durations,cyclePath:cycle,occupiedWriterConflictRejected:true};
if(process.argv[2]){fs.mkdirSync(process.argv[2],{recursive:true});fs.writeFileSync(process.argv[2]+'/report.json',JSON.stringify(report,(_,v)=>typeof v==='bigint'?v.toString():v,2)+'\n');
 const colors=['#5bc5ac','#e7b35f','#bb99e6','#75bde4'],ids=['blur','scale','frameReady','show'];const g=sample();g.signal('firstPixels',ms(112));
 const tags=g.rows().map((r,i)=>{let x=110+Number(r.start)/250,y=45+i*36,w=Math.max(3,Number(r.end-r.start)/250);return '<text x="8" y="'+(y+13)+'">'+r.cue.id+'</text><rect x="'+x+'" y="'+y+'" width="'+w+'" height="15" fill="'+colors[i]+'"/>';});
 fs.writeFileSync(process.argv[2]+'/schedule.svg','<svg xmlns="http://www.w3.org/2000/svg" width="760" height="208"><rect width="760" height="208" fill="#152331"/><g fill="white" font-family="sans-serif" font-size="13"><text x="8" y="22">Live first frame: 112 ms. Final opacity ready: 152 ms.</text>'+tags.join('')+'</g></svg>');}
console.log('Absolute graph replay: 5 presentation partitions, delayed gate, reverse nested rational clock, cancel+rollback and composed >2^53 epoch pass.');
