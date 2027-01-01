import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {micros, Timeline, ScalarTrack} from './dist/timeline.js';

const data=JSON.parse(readFileSync('../../fixtures/clock_vectors.json','utf8'));
const clock=new Timeline(micros(data.durationUs),data.marksUs.map(micros));
for(const c of data.cases) {
    const ev=clock.events(micros(c.from),micros(c.to));
    assert.deepEqual(ev.hits,c.hits.map(micros));
    assert.equal(ev.total,BigInt(c.hits.length));
}
assert.equal(new Timeline(1n,[0n]).events(-(2n**63n),2n**63n-1n,2).total,2n**64n-1n);
assert.throws(()=>micros("9223372036854775808"));
const t=[0n,2000000n];
assert.equal(new ScalarTrack(t,[0,1],"CUBICSPLINE",[0,0],[1,0]).sample(1000000n),.75);
assert.equal(new ScalarTrack(t,[0,1],"STEP").sample(1999999n),0);
assert.equal(new ScalarTrack(t,[0,1],"LINEAR").sample(1000000n),.5);
assert.throws(()=>new ScalarTrack([1n,1n],[0,1],"LINEAR"));
console.log("TS clock vectors, int64 boundaries and scalar STEP/LINEAR/CUBICSPLINE passed");
