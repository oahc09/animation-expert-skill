// Offline authored stimulus. Never opens a microphone or retains a PCM recording.
import {FaceMixer} from './dist/face.js';
import {AudioFeatures, SignalBus} from './dist/signals.js';
const mix=new FaceMixer({viseme:false,minCutoff:3,beta:.06}),fft=new AudioFeatures(),bus=new SignalBus();
let seed=42,ear=0,pulse=0,kick=0,all=[],events=[];
const noise=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/2147483648-1;};
const stop=bus.subscribe(e=>{
 events.push(e.kind);if(e.kind==='blow')ear=1;if(e.kind==='touch')kick=1;if(e.kind==='beat')pulse=1;
});
bus.permission(true);
for(let i=0;i<=184;i++){
 const t=i*.016; events=[];ear*=Math.exp(-.016/.32);pulse*=Math.exp(-.016/.16);kick*=Math.exp(-.016/.25);
 let scores={};
 if(i>=12&&i<32)scores={blinkLeft:1};
 if(i>=32&&i<60)scores={gazeX:1,gazeY:.22,viseme:.75,smile:.5};
 if(i>=75&&i<98)scores={surprise:.85,gazeX:-.45};
 if(i>=126&&i<142)scores={blinkRight:1,smile:1};
 // A single low-band tone pulse and a deterministic, high-frequency broadband noise burst are test inputs.
 const samples=Float32Array.from({length:256},(_,n)=> i===61?(.9*Math.sin(2*Math.PI*6*n/256)):(i>=71&&i<=96?noise()*.36:0));
 if(i===116)bus.permission(false);
 const s=fft.analyze(samples,16000,t+.008);bus.audio(s);
 if(i===125)bus.touch(t+.001);
 const face=mix.sample({actor:'lamb-42',seconds:t,scores}).rig2d;
 all.push({i,t,face,ear,pulse,kick,events:[...events],rms:s.rms,bin:s.peakBin,flux:s.flux,permission:i<116});
}
stop();bus.dispose();console.log(JSON.stringify(all));
