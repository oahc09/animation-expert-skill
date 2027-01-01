import {GestureDriver} from './dist/gesture-window.js';
const $=s=>document.querySelector(s),stage=$('#stage'),tile=$('#shared');
let driver,clock=0,stamp=0,raf=0,active=false,pointer=null,events=[],ticks=[];
const clamp=x=>Math.max(0,Math.min(1,x));
function paint(t) {
  clock=t;const f=driver.frame(t),p=clamp(f.progress),parent=$(f.owner==='window'?'#content':'#proxy');
  if(tile.parentNode!==parent)parent.appendChild(tile); // one object; preserve identity & offset in the common stage.
  const rect=f.rect;Object.assign(tile.style,{left:rect.x+'px',top:rect.y+'px',width:rect.w+'px',height:rect.h+'px',borderRadius:f.radius+'px'});
  // Both parents share the same coordinate/opacity space. Fade only the background layer, never inherited opacity on the shared tile.
  $('#wall').style.opacity=String(.8-.45*p);$('#content').style.opacity='1';
  $('#content').style.background='rgba(70,104,105,'+(p*.65)+')';
  tile.querySelector('.mark').style.fontSize=(24+14*p)+'px';$('#state').value=(driver.base.terminal||f.driver)+' / '+f.owner;
  return f;
}
function reset(){cancelAnimationFrame(raf);active=false;pointer=null;events=[];ticks=[];driver=new GestureDriver('icon',stage.clientWidth,stage.clientHeight,.5);return paint(0);}
function live(){reset();active=true;stamp=performance.now();const frame=ms=>{
  if(!active)return;let t=(ms-stamp)/1000;const f=paint(t);ticks.push(ms);
  const ended=pointer===null && f.driver!=='gesture' ? driver.base.finish(t,driver.base.epoch) : null;if(ended){events.push(['terminal',ended]);active=false;paint(t);return;}raf=requestAnimationFrame(frame);
};raf=requestAnimationFrame(frame);}
function ready(e=driver.base.epoch){let ok=driver.base.ready(e);events.push(['ready',e,ok]);paint(clock);return ok;}
function pointerDown(e){if(pointer!==null||!driver.down(clock,e.clientX))return;pointer=e.pointerId;stage.setPointerCapture(pointer);events.push(['down',clock]);paint(clock);}
function pointerMove(e){if(pointer!==e.pointerId)return;driver.move(clock,e.clientX);events.push(['move',clock]);paint(clock);}
function release(e,cancel){if(pointer!==e.pointerId)return;const finish=!cancel&&driver.frame(clock).progress>=.5;driver.raise(clock,finish);events.push([finish?'advance':'return',clock]);pointer=null;paint(clock);}
stage.addEventListener('pointerdown',pointerDown);stage.addEventListener('pointermove',pointerMove);stage.addEventListener('pointerup',e=>release(e,false));stage.addEventListener('pointercancel',e=>release(e,true));
$('#launch').onclick=live;$('#ready').onclick=()=>ready();$('#restart').onclick=reset;
window.sharedGesture={reset,paint,ready,snapshot:()=>driver.frame(clock),get epoch(){return driver.base.epoch;},events:()=>events.slice(),frames:()=>ticks.slice(), // real/input diagnostic hooks
  retarget(t,x){driver.down(t,0);driver.move(t,x);paint(t);return driver.base.epoch;},
  end(t,b){const e=driver.raise(t,b);paint(t);return e;},finish(t,e){const result=driver.base.finish(t,e);if(result)events.push(['terminal',result]);paint(t);return result;}};
reset();
