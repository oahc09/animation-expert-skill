import assert from 'node:assert/strict';
import {FaceMixer} from './dist/face.js';
import {AudioFeatures, InertialPose, SignalBus} from './dist/signals.js';
const profile={viseme:false,minCutoff:2,beta:.09,calibration:{blinkLeft:[.2,.8]}};
const mix=new FaceMixer(profile),almost=(a,b,eps=1e-9)=>assert.ok(Math.abs(a-b)<=eps,`${a} ≠ ${b}`);
const sample=(actor,seconds,scores,flags={})=>mix.sample({actor,seconds,scores,...flags});
let result=sample('A',0,{blinkLeft:.6,viseme:.75,gazeX:1});
almost(result.morph3d.blinkL,2/3);almost(result.rig2d.mouthOpen,.75);almost(result.rig2d.lipShape,0);assert.ok(result.missing.includes('jaw'));
for(let k=0;k<10;k++)for(const left of [true,false]){
  mix.reset('face');const canonical=left?{blinkLeft:.8}:{blinkRight:1};
  const ref=sample('face',0,canonical);mix.reset('face');
  const flipped=sample('face',0,left?{blinkRight:.8}:{blinkLeft:1},{inputMirrored:true});assert.deepEqual(flipped.rig2d,ref.rig2d);
  mix.reset('face');const preview=sample('face',0,canonical,{previewMirrored:true});assert.deepEqual(preview.morph3d,ref.morph3d);
  assert.equal(ref.rig2d[left?'eyeOpenL':'eyeOpenR'],0);assert.equal(ref.rig2d[left?'eyeOpenR':'eyeOpenL'],.72);
}
const full=sample('A',1,{blinkLeft:.8,wideLeft:1,gazeX:1,gazeY:1,surprise:1});
assert.equal(full.morph3d.wideL,0);assert.equal(full.rig2d.pupilXL,0);assert.equal(full.rig2d.pupilYL,0);assert.equal(full.rig2d.pupilXR,1);
assert.throws(()=>sample('A',1,{}));assert.equal(sample('B',1,{}).morph3d.blinkL,0);
assert.equal(sample('A',2,{}).rig2d.mouthOpen,0);
const invalid=new FaceMixer({...profile,viseme:true,calibration:{smile:[.4,.4]}}).sample({actor:'x',seconds:0,scores:{smile:1,viseme:.8}});
assert.deepEqual(invalid.invalid,['smile']);assert.equal(invalid.rig2d.lipShape,.8);
const analyzer=new AudioFeatures(),rate=16_000,N=256;
const tone=Float32Array.from({length:N},(_,i)=>Math.sin(2*Math.PI*1000*i/rate));
const silent=analyzer.analyze(new Float32Array(N),rate,0),tone1=analyzer.analyze(tone,rate,.016),tone2=analyzer.analyze(tone,rate,.032);
assert.equal(tone1.peakBin,16);assert.equal(tone1.binHz,62.5);almost(tone1.rms,Math.SQRT1_2,1e-6);
assert.ok(tone1.flux>0);assert.equal(tone2.flux,0);assert.equal(silent.highRatio,0);assert.equal(tone1.center,.008);
assert.throws(()=>analyzer.analyze(tone,rate,.016));assert.ok(!Object.values(tone1).some(ArrayBuffer.isView));
const replay=()=>{
 const b=new SignalBus(),events=[],unsub=b.subscribe(e=>events.push(e));
 const feature=(t,r,bands,flux=0)=>({...silent,center:t,rms:r,highRatio:bands,flux});
 b.audio(feature(-.1,.7,.8));b.touch(0);b.permission(true);
 b.audio(feature(.02,.1,.1,.01));b.audio(feature(.04,.12,.1,.01));
 for(let j=0;j<20;j++)b.audio(feature(.08+j*.016,.12,.8));
 b.audio(feature(.42,.005,.1));b.permission(false);b.audio(feature(.44,.3,.8));b.touch(.45);
 b.touch(.45);unsub();b.touch(.5);b.dispose();b.touch(.6);assert.throws(()=>b.subscribe(()=>{}));return events;
};
assert.deepEqual(replay(),replay());assert.deepEqual(replay().map(x=>x.kind),['touch','beat','blow','touch']);
const pose=new InertialPose();let q,maxErr=0;
for(let i=0;i<=250;i++){
 const p=pose.sample(i/250,[0,0,Math.PI/2],[0,0,1]);assert.equal(p.available,i!==0);q=p.q;
 maxErr=Math.max(maxErr,Math.abs(Math.hypot(...q)-1));
}
assert.ok(maxErr<1e-5);almost(2*Math.atan2(q[3],q[0]),Math.PI/2,1e-5);
assert.equal(pose.sample(3,[0,0,0],[0,0,1]).available,false);
const synthetic={bin:tone1.peakBin,rms:tone1.rms,quaternionNormMaxError:maxErr,events:replay()};
console.log('Face/signal replay: 20 unilateral probes × 3 mirror modes, synthetic FFT + 251 IMU samples, deterministic denial/touch:',JSON.stringify(synthetic));
