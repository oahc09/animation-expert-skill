import {pathToFileURL} from 'node:url';import {resolve} from 'node:path';import {writeFileSync} from 'node:fs';
const [basepath,currentpath,out]=process.argv.slice(2);const old=await import(pathToFileURL(resolve(basepath))),now=await import(pathToFileURL(resolve(currentpath)));
const keys=Array.from({length:8192},(_,i)=>BigInt(i*16)),values=keys.map((_,i)=>Math.sin(i*.125)),seq=Array.from({length:2300},(_,i)=>BigInt(44100+i*6)),rnd=seq.map((_,i)=>BigInt(i*7919%131100));
const report={node:process.version,scope:'JS CPU same process, both loaded from exact before and after build. Not device frame time.',rows:[]};
for(const [kind,times] of [['monotone',seq],['random',rnd]]){
 const b=new old.ScalarTrack(keys,values,'LINEAR'),n=new now.ScalarTrack(keys,values,'LINEAR'),cursor=n.cursor();
 const N=times.length;
 function take(fn){let sum=0;const t=performance.now();for(let i=0;i<N;i++)sum+=fn(times[i]);return [performance.now()-t,sum];}
 const samples={old:[],binary:[],cursor:[]},fns={old:q=>b.sample(q),binary:q=>n.sample(q),cursor};
 for(const fn of Object.values(fns))take(fn);
 for(let rep=0;rep<5;rep++){const names=rep%2?['binary','old','cursor']:['cursor','old','binary'];let reference;
  for(const name of names){const [dt,sum]=take(fns[name]);if(reference!==undefined&&reference!==sum)throw Error('numerical drift');reference=sum;samples[name].push(dt);}
 }
 report.rows.push({kind,keys:keys.length,samples:N,milliseconds:samples,medianMs:Object.fromEntries(Object.entries(samples).map(([k,v])=>[k,[...v].sort((a,b)=>a-b)[2]]))});
}writeFileSync(out,JSON.stringify(report,null,2)+'\n');console.log(report.rows.map(v=>[v.kind,v.medianMs]));
