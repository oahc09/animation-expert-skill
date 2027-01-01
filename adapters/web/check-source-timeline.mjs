import assert from 'node:assert/strict';import {Timeline,ScalarTrack} from './dist/timeline.js';
const marks=[0n,2n,2n,6n],clock=new Timeline(7n,marks);
for(let af=-20;af<21;af++)for(let bf=-20;bf<21;bf++){
 const a=BigInt(af),b=BigInt(bf),expect=[];for(let i=-4n;i<=3n;i++)for(const m of marks){const t=i*7n+m;if(a<b?t>a&&t<=b:t>=b&&t<a)expect.push(t);}
 if(a>b)expect.reverse();for(const limit of [0,1,2,32]){const r=clock.events(a,b,limit);assert.equal(r.total,BigInt(expect.length));assert.deepEqual(r.hits,expect.slice(0,limit));}
}
const times=Array.from({length:4096},(_,i)=>BigInt(i*8)),values=times.map((t,i)=>Math.cos(i/12));const base=new ScalarTrack(times,values,'LINEAR'),cursor=base.cursor(),another=base.cursor();
const oracle=t=>{if(t<=0n)return values[0];if(t>=times.at(-1))return values.at(-1);const i=Number(t/8n),f=Number(t%8n)/8;return values[i]+f*(values[i+1]-values[i]);};
for(const t of [...Array.from({length:3000},(_,i)=>BigInt(i*3)),...Array.from({length:4000},(_,i)=>BigInt((i*5393)%35000-100)),0n,32760n,32761n]){
 assert.equal(base.sample(t),oracle(t));assert.equal(cursor(t),oracle(t));assert.equal(another(32760n-t),oracle(32760n-t));
}const prior=cursor(0n);values[0]=prior+20;assert.equal(cursor(0n),prior);assert.equal(base.sample(0n),prior+20);
for(const mode of ['STEP','CUBICSPLINE']){const track=new ScalarTrack([0n,1000n,1027n,1900n],[3,0,1,-2],mode,[1,0,3,1],[0,1,0,4]),seek=track.cursor();for(const t of [1900n,2n,650n,1000n,1027n,-100n])assert.equal(seek(t),track.sample(t));}
console.log('OK: 1,681 finite positive/negative intervals with duplicate boundary events, 7,003 sequential/random cursor samples, independent cursor ownership.');
