/** Read one MONO signed PCM16LE stream on stdin; emit only decisions, never audio. */
import {readFileSync} from 'node:fs';
import {AudioFeatures,SignalBus} from './dist/signals.js';
const rate=Number(process.argv[2]);
if(!Number.isInteger(rate)||rate<4000||rate>192000)throw Error('invalid sample rate');
const b=readFileSync(0);if(b.length%2)throw Error('truncated PCM16');
const n=256,total=b.length/2,hop=n/2;
if(total<n)throw Error('clip is shorter than one analysis window');
const samples=new Float32Array(n),bus=new SignalBus(),extractor=new AudioFeatures(),events=[];
bus.permission(true);bus.subscribe(e=>events.push(e));let windows=0;
for(let end=n;end<=total;end+=hop){
  for(let i=0;i<n;i++)samples[i]=b.readInt16LE(2*(end-n+i))/32768;
  bus.audio(extractor.analyze(samples,rate,end/rate));windows++;
}
bus.dispose();
console.log(JSON.stringify({samples:total,windows,rate,events:events.map(e=>({kind:e.kind,seconds:e.seconds}))}));