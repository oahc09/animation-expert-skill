import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JetCurve,classify,Quintic,spring} from './dist/continuity.js';
const options=process.argv.slice(2),dir=new URL('../../reports/v1.0.1/host/continuity/',import.meta.url);
const gold=JSON.parse(fs.readFileSync(new URL('spring-oracle.json',dir)));
let err=0;for(const v of gold.rows){const args=[v.x,v.v,v.target,v.w,v.z,v.t].map(Number),q=spring(...args);
  err=Math.max(err,Math.abs(q.x-Number(v.exactX)),Math.abs(q.v-Number(v.exactV)));}
assert.ok(err<1e-8,err);
const sample=[],seams=[];
for(const T of [.17,1,2.5])for(const [kind,m] of [['hermite',2],['minimumJerk',3],['minimumSnap',4]]){
  const a=[0,0,0,0].slice(0,m),b=[1,0,0,0].slice(0,m),curve=new JetCurve(kind,T,a,b);
  for(let j=0;j<m;j++)for(const [at,truth] of [[0,a],[T,b]])assert.ok(Math.abs(curve.derivative(at,j)-truth[j])<1e-7);
  const n=400;let energy=0;
  for(let i=0;i<n;i++){let v=curve.derivative((i+.5)*T/n,m);energy+=v*v*T/n;}
  assert.ok(Math.abs(energy/curve.energy()-1)<.001);
  if(kind==='minimumJerk'){
    const q=new Quintic(T,{x:0,v:0,a:0},{x:1,v:0,a:0});
    for(let i=0;i<=40;i++){const t=T*i/40;const s=q.sample(t);[s.x,s.v,s.a,s.jerk].forEach((v,k)=>assert.ok(Math.abs(v-curve.derivative(t,k))<1e-6));}}
  sample.push({kind,T,energy:curve.energy(),energyByQuadrature:energy});}
const T=.41,orig=new JetCurve('minimumSnap',T,[.2,2,-1,6],[1,0,0,0]);const cut=.17,previous=orig.jet(cut),tol=[1e-7,1e-7,1e-7,1e-6];
for(const [kind,m] of [['hermite',2],['minimumJerk',3],['minimumSnap',4]]){let q=new JetCurve(kind,.31,previous.slice(0,m),[-.3,0,0,0].slice(0,m));
 const r=classify('retarget-'+kind,previous,q.jet(0),tol);assert.equal(r.grade,'C'+(m-1));seams.push(r);}
const reset=classify('bad-reset',previous,[previous[0],0,0,0],tol);assert.equal(reset.firstBroken,'velocity');assert.equal(reset.grade,'C0');seams.push(reset);
seams.push(classify('skipped-channel',[0,0,0,0],[20,0,0,0],tol,'discrete'));assert.equal(seams.at(-1).grade,'EXEMPT');
assert.throws(()=>new JetCurve('minimumSnap',0,[1,0,0,0],[0,0,0,0]));
// The actual T06 full-rig cuts carry measured one-sided speeds: not proof of C2 in orientation.
const real=JSON.parse(fs.readFileSync(new URL('../full-transition/report.json',dir)));const cuts=real.transitions.map(r=>({t:r.at,clip:r.clip,
  inertialVelocityDelta:r.mode.inertial.angularVelocityJump,linearVelocityDelta:r.mode.crossfade.angularVelocityJump,
  inertialAccelerationBefore:r.mode.inertial.angularAccelerationBefore,inertialAccelerationAfter:r.mode.inertial.angularAccelerationAfter}));
assert.equal(cuts.length,4);assert.ok(cuts.every(r=>r.inertialVelocityDelta<.004&&r.linearVelocityDelta>1));
const result={maxOracleError:err,oraclePrecisionDigits:gold.precision,oracleSamples:gold.rows.length,curves:sample,seams,realRigCuts:cuts};
if(options[0]){fs.mkdirSync(options[0],{recursive:true});fs.writeFileSync(options[0]+'/report.json',JSON.stringify(result,null,2)+'\n');
 let lines=['t,position,velocity,acceleration,jerk']; const q=new JetCurve('minimumSnap',.31,previous,[-.3,0,0,0]);
 for(let i=0;i<=300;i++){const t=.48*i/300;lines.push([t,...(t<=cut?orig.jet(t):q.jet(t-cut))].join(','));}
 fs.writeFileSync(options[0]+'/derivatives.csv',lines.join('\n')+'\n');}
console.log('Continuity oracle, nine curve energies, C0-C3, declared discontinuity and four live clipped-rig retargets pass: '+err);
