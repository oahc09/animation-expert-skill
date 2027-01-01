import assert from 'node:assert/strict';
import {riveDriver} from './rive-driver.mjs';
let calls=[],n=0,fired=0,external=0;
let m={advanceAndApply(s){calls.push(s);n++;},stateChangedCount(){return 1;},stateChangedNameByIndex(){return 'same motion';},reportedEventCount(){return 1;}};
let d=riveDriver(m,()=>external++);
assert.equal(d.step(0).eventCount,1);assert.equal(d.step(0).eventCount,0);d.trigger({asTrigger:()=>({fire:()=>fired++})});
assert.equal(d.step(0).states[0],'same motion');assert.equal(d.step(.1).states[0],'same motion');
d.markDirty();assert.equal(d.step(0).eventCount,1);assert.deepEqual(calls,[0,0,.1,0]);assert.equal(external,4);assert.equal(fired,1);assert.throws(()=>d.step(-1));d.close();assert.throws(()=>d.markDirty());console.log('Rive host adapter: external work at zero delta, no replay, repeated names preserved, owned close.');
