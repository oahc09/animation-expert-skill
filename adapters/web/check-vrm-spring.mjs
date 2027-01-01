import assert from 'node:assert/strict';import {capsuleFraction,springProfile} from './vrm-spring.mjs';
assert.equal(capsuleFraction(1,2,3,1,2,3,2,3,4),0);
for(const k of [-4,-.25,0,.37,.5,.9,1,1.5,3.1]){
  // The chosen n is orthogonal to d, so the unconstrained answer from p=a+kd+n is analytically known.
  const a=[2,-3,5],d=[2,1,-4],n=[1,-2,0],b=a.map((x,j)=>x+d[j]),p=a.map((x,j)=>x+k*d[j]+n[j]);
  assert(Math.abs(capsuleFraction(...a,...b,...p)-Math.min(1,Math.max(0,k)))<1e-13);
}
assert.throws(()=>springProfile({}, {specVersion:'0.0'},[]),/unsupported/);
assert.throws(()=>springProfile({}, {specVersion:'1.0',springs:[{joints:[]}]},[]),/unsupported/);
assert.throws(()=>springProfile({}, {specVersion:'1.0',colliders:[{node:1,shape:{plane:{}}}]},[]),/unsupported/);
assert.throws(()=>springProfile({}, {specVersion:'1.0',colliderGroups:[{colliders:[1]}]},[]),/unknown/);
console.log('VRM source-profile guards and axial/oblique/degenerate capsule nearest points pass.');
