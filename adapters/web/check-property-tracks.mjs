import assert from 'node:assert/strict';import {mkdirSync,writeFileSync} from 'node:fs';
import {Timeline} from './dist/timeline.js';
import {TimelineSampler,AttachmentTrack,EventCursor,layerBudget,TrackMixer,resolveSettled} from './dist/property-tracks.js';
const near=(a,b,eps=1e-9)=>assert.ok(Math.abs(a-b)<eps,`${a} vs ${b}`);
const curve=new TimelineSampler([{t:0n,v:2,curve:[0,1/3,0,2/3]},{t:1000000n,v:12,curve:'step'},{t:2000000n,v:-4}]);
// x=u^3 and y=u yields independent cubic-root oracle (including seeks).
for(let b=0;b<2;b++)for(let n=0;n<=1000;n++){const k=b?(n*773)%1001:n;near(curve.sample(BigInt(k*1000),!!b),2+10*Math.cbrt(k/1000));}
assert.equal(curve.sample(1999999n),12);assert.equal(curve.sample(2000000n),-4);
const slots=new AttachmentTrack([{t:20n,name:'spring'},{t:80n,name:null},{t:100n,name:'winter'}]);
assert.deepEqual([19n,20n,79n,80n,100n,25n].map(t=>slots.sample(t)),[null,'spring','spring',null,'winter','spring']);
const ms=n=>BigInt(n)*1000n,asMs=a=>a.map(t=>Number(t)/1000);
const t=new Timeline(ms(100),[ms(20),ms(80)]),events=new EventCursor(t,ms(10));
const fw=asMs(events.advance(ms(250)).hits);assert.deepEqual(fw,[20,80,120,180,220]);
const bw=asMs(events.advance(ms(-20)).hits);assert.deepEqual(bw,[220,180,120,80,20,-20]);events.seek(ms(80));assert.deepEqual(events.advance(ms(80)).hits,[]);
assert.deepEqual(asMs(events.advance(ms(20)).hits),[20]);const fwdOnly=new EventCursor(t,ms(100),false);assert.deepEqual(fwdOnly.advance(0n).hits,[]);assert.deepEqual(asMs(fwdOnly.advance(ms(120)).hits),[20,80,120]);
const {out,trace}=layerBudget({arm:2,head:7,foot:4},[{id:'high',weight:.6,values:{arm:10},mask:['arm']},{id:'low',weight:.5,values:{arm:20,foot:100},mask:['arm']},{id:'add',add:true,weight:.5,values:{head:2}}]);near(trace.find(w=>w.layer==='low').weight,.2);near(out.arm,10.4);near(out.foot,4);near(out.head,8);
const m=new TrackMixer({arm:0,foot:4,body:0});m.transition(0,1,{arm:{x:15,v:0},body:{x:10,v:0}});const a=m.at(.4);
const hold=m.transition(.4,.6,{body:{x:7,v:-.1}});near(m.at(.4).arm.x,a.arm.x);near(m.at(.4).arm.v,a.arm.v);assert.ok(hold.some(w=>w.key==='arm'&&w.kind==='hold'));
const b=m.at(.65);m.transition(.65,.8,{arm:{x:25,v:0}});near(m.at(.65).arm.x,b.arm.x);near(m.at(.65).arm.v,b.arm.v);near(m.at(1.45).arm.x,25);near(m.at(.65).foot.x,4);
m.transition(2,.3,{},'release');near(m.at(2.3).arm.x,0);
assert.equal(resolveSettled('0',k=>+k===16?null:String(+k+1)).length,17);assert.throws(()=>resolveSettled('0',k=>String(+k+1)),/16 -> 17/);assert.throws(()=>resolveSettled('A',k=>k==='A'?'B':'A'),/A -> B -> A/);
if(process.argv[2]){mkdirSync(process.argv[2],{recursive:true});writeFileSync(process.argv[2]+'/per-property-trace.json',JSON.stringify({forwardMs:fw,reverseMs:bw,layers:trace,interrupt:[a,b],missing:hold,cubicRootOracleSamples:2002},null,2)+'\n');}
console.log('2002 independent cubic-root samples; forward/reverse events, discrete attachment timelines, sparse tracks and interrupted per-property velocity pass.');
