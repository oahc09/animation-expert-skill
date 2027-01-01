import Rive from './runtime.mjs';
import {riveDriver} from './driver.mjs';
export async function capture(path){
  const r=await Rive({locateFile:()=>'/rive.wasm'}), result={};
  for(const tag of ['transition','triggers']){
    const bytes=new Uint8Array(await (await fetch('/'+tag+'.riv')).arrayBuffer());
    const f=await r.load(bytes,undefined,false),a=f.defaultArtboard();if(a.hasAudio)throw Error('This probe only accepts the two silent fixtures');
    const sm=new r.StateMachineInstance(a.stateMachineByIndex(0),a);
    const canvas=document.createElement('canvas');canvas.width=128;canvas.height=128;const renderer=r.makeRenderer(canvas);
    function draw(){renderer.clear();renderer.save();renderer.align(r.Fit.contain,r.Alignment.center,{minX:0,minY:0,maxX:128,maxY:128},a.bounds);a.draw(renderer);renderer.restore();renderer.flush();r.resolveAnimationFrame();return canvas.getContext('2d').getImageData(0,0,128,128).data;}
    async function digest(p){let h=await crypto.subtle.digest('SHA-256',p);return Array.from(new Uint8Array(h),x=>x.toString(16).padStart(2,'0')).join('');}
    const driver=riveDriver(sm,dt=>a.advance(dt));const inputs=Array.from({length:sm.inputCount()},(_,i)=>sm.input(i));let prev=null;const rows=[];
    const stream=tag==='transition'?[[.1,0],[0,0],[0,0],[2,0],[0,0],[0,0]]:[[.1,0],[0,1],[0,0],[0,0],[.1,1],[0,0],[0,0]];
    for(const [dt,fire] of stream){if(fire){if(path==='adapter')driver.trigger(inputs[0]);else inputs[0].asTrigger().fire();}let changed=[],events=0;
      if(path==='adapter'){const res=driver.step(dt);changed=res.states;events=res.eventCount;}
      else if(path!=='skip-all-zero'||dt!==0){sm.advanceAndApply(dt);a.advance(dt);changed=Array.from({length:sm.stateChangedCount()},(_,i)=>sm.stateChangedNameByIndex(i));events=sm.reportedEventCount();}
      const p=draw();let diff=null,opaque=0,lum=0;if(prev)diff=0;for(let i=0;i<p.length;i+=4){if(p[i+3]){opaque++;lum+=p[i]+p[i+1]+p[i+2];}if(prev&&(p[i]!==prev[i]||p[i+1]!==prev[i+1]||p[i+2]!==prev[i+2]||p[i+3]!==prev[i+3]))diff++;}
      rows.push({dt,fire,changed,events,rgba:await digest(p),diffPixels:diff,nonTransparentPixels:opaque,meanLuma:opaque?lum/(3*opaque):null});prev=new Uint8ClampedArray(p);
    }
    result[tag]={art:a.name,sm:a.stateMachineByIndex(0).name,audio:a.hasAudio,inputs:inputs.map(v=>v.name),rows};driver.close();sm.delete();a.delete();f.delete();renderer.delete();
  }return result;
}