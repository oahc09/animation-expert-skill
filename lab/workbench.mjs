import {RigDesk,read,pose,compare,prune,trajectory,profile,conversion,sampler,avSync} from '../adapters/web/dist/rig-workbench.js';
const names=['Asset inspector','Curve editor','Bone editor','Weight correction','Trajectory','Frame compare','Performance','Optimize','Timeline preview','Convert'];
const $=s=>document.getElementById(s),dom=(name,props={})=>Object.assign(document.createElement(name),props);
let proposal=null,audioContext=null,audioStart=0,audioBaseline=0,avLast=null,dragging=false;
let edit,source,index=0,mode=0,us=500000,epoch=0,seq=0,playing=0,isPlaying=false,operation='',initialEnd=0;
const short=n=>Number(n).toFixed(3), fmt=v=>JSON.stringify(v,null,2);
const controls=$('controls'),cv=$('stage'),cx=cv.getContext('2d');
function note(){return 'Revision '+edit.revision+' · '+edit.count+' undo entries · '+edit.d.vertices.length+' vertices';}
function importProject(src){const next=new RigDesk(src);edit=next;proposal=null;avLast=null;audioContext?.close();audioContext=null;source=read(next.original);index=source.vertices.findIndex(([x,y])=>x===3&&y===2);if(index<0)index=0;us=Math.round(source.durationUs/2);initialEnd=us;playing++;isPlaying=false;operation='';build();}
function overlay(p,color,alpha=1,wire=false){const scale=16,ox=72,oy=29;cx.save();cx.globalAlpha=alpha;
 for(let i=0;i<edit.d.faces.length;i++){const tri=edit.d.faces[i];cx.beginPath();for(let j=0;j<3;j++){const [x,y]=p[tri[j]],px=ox+x*scale,py=oy+y*scale;if(j)cx.lineTo(px,py);else cx.moveTo(px,py);}cx.closePath();cx.fillStyle=color||({e:'#d6a68d',q:'#b99285',h:'#e2d9b8',b:'#c2ab8a'}[edit.d.regions[i]]||'#9cbdba');cx.fill();cx.strokeStyle=wire?'#3c554a':cx.fillStyle;cx.lineWidth=wire?.7:.5;cx.stroke();}
 cx.restore();}
const xy=([x,y])=>[72+16*x,29+16*y];
function paint(){const d=edit.d,w=pose(d,us),before=pose(source,us);cx.clearRect(0,0,cv.width,cv.height);cx.fillStyle='#152521';cx.fillRect(0,0,500,360);
 cx.strokeStyle='#243a32';for(let x=8;x<500;x+=16){cx.beginPath();cx.moveTo(x,0);cx.lineTo(x,360);cx.stroke();}for(let y=13;y<360;y+=16){cx.beginPath();cx.moveTo(0,y);cx.lineTo(500,y);cx.stroke();}
 overlay(w,null,1,mode===3);if(mode===5){const p=compare(before,w);for(let i=0;i<w.length;i++){const a=xy(before[i]),b=xy(w[i]);if(Math.hypot(a[0]-b[0],a[1]-b[1])>.5){cx.strokeStyle='#fb8362';cx.beginPath();cx.moveTo(...a);cx.lineTo(...b);cx.stroke();}}}
 if(mode===4){const path=trajectory(d,index).path;cx.strokeStyle='#efbc72';cx.lineWidth=2;cx.beginPath();path.forEach((p,j)=>j?cx.lineTo(...xy(p)):cx.moveTo(...xy(p)));cx.stroke();cx.lineWidth=1;}
 const pivot=xy(d.pivot);cx.fillStyle='#455c4f';cx.beginPath();cx.arc(...pivot,5,0,Math.PI*2);cx.fill();
 const v=xy(w[index]);cx.fillStyle='#9ee4c6';cx.strokeStyle='#18241b';cx.beginPath();cx.arc(...v,4,0,Math.PI*2);cx.fill();cx.stroke();
 cx.fillStyle='#b3c8ac';cx.font='11px system-ui';cx.fillText('MARKET LAMB   /   REST + POSE',14,337);
 $('caption').textContent=d.name+' · '+Math.round(us/1000)+' ms · vertex '+index;
 $('status').textContent=note();}
function dat(){const d=edit.d;switch(mode){
 case 0:return {sourceSHA256:d.sourceSHA256,triangles:d.faces.length,vertices:d.vertices.length,extraFields:Object.keys(d).filter(x=>!['format','name','sourceSHA256','faces','vertices','weights','pivot','regions','keys','durationUs'].includes(x)),units:'source px / Y down'};
 case 1:return {timeUs:d.keys[1].us,angleDegrees:d.keys[1].v,curve:d.keys[0].curve||'linear',previewAngle:sampler(d).sample(BigInt(us))};
 case 2:return {joint:'ear-L',pivot:d.pivot,influence:'paired with rest / head'};
 case 3:return {vertex:index,ear:d.weights[index],rest:1-d.weights[index],sum:1,proposal:proposal?{peers:proposal.peers,revision:proposal.ticket,decision:proposal.decision}:null};
 case 4:{const t=trajectory(d,index);return {vertex:index,samples:t.path.length,pathLength:t.length,start:t.path[0],end:t.path.at(-1)};}
 case 5:return {sourceTimeUs:us,...compare(pose(source,us),pose(d,us)),units:'source px'};
 case 6:return operation||'Run local CPU sampling (not GPU or screen-present time).';
 case 7:return {keyCount:d.keys.length,last:operation||'Remove mathematically redundant linear keys only.'};
 case 8:return {timeUs:us,audioSync:avLast,angle:sampler(d).sample(BigInt(us))};
 case 9:{const baked=conversion(d);return {target:baked.target,frames:baked.frames.length,omitted:baked.omitted,editableExport:'retains source extensions'};}
}}
function refresh(){paint();const v=dat();$('result').textContent=typeof v==='string'?v:fmt(v);}
function button(id,caption,cb){const b=dom('button',{id,textContent:caption});b.onclick=cb;controls.append(b);}
function range(id,caption,lo,hi,step,value,cb){const l=dom('label',{textContent:caption}),x=dom('input',{id,type:'range',min:lo,max:hi,step,value});l.append(x);controls.append(l);let drag=++seq;x.onpointerdown=()=>drag=++seq;x.oninput=()=>{cb(Number(x.value),id+':'+drag);refresh();};}
function save(name,data){const a=dom('a',{download:name}),url=URL.createObjectURL(new Blob([data],{type:'application/json'}));a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function change(k,g,f){edit.change(k,g,performance.now(),f);}
function build(){controls.replaceChildren();$('title').textContent=names[mode];for(const x of $('nav').children)x.setAttribute('aria-pressed',String(+x.dataset.index===mode));const d=edit.d;
 if(mode===0)controls.append(dom('p',{textContent:'Inspect the immutable source identity and editing mesh.'}));
 if(mode===1){range('angle','Second key angle (degrees)',-90,90,1,d.keys[1].v,(n,g)=>change('key.1',g,s=>s.keys[1].v=n));button('ease','Ease first segment',()=>{change('ease.0','btn'+(++seq),s=>s.keys[0].curve=[.22,.1,.58,1]);refresh();});}
 if(mode===2)range('pivotX','Ear attachment, rest X',0,20,.1,d.pivot[0],(n,g)=>change('pivot.x',g,s=>s.pivot[0]=n));
 if(mode===3||mode===4){range('vertex','Inspect vertex',0,d.vertices.length-1,1,index,n=>{index=n;if(mode===3)$('weight').value=d.weights[index];});}
 if(mode===3)range('weight','Moving ear influence',0,1,.01,d.weights[index],(n,g)=>change('weight.'+index,g,s=>s.weights[index]=n));
 if(mode===3){button('solve','Estimate neighbor weight',()=>{const ticket=edit.revision,gen=epoch,i=index,d=edit.d;const worker=new Worker('weight-worker.mjs',{type:'module'});
 worker.onmessage=e=>{worker.terminate();if(epoch!==gen)return;proposal={...e.data,gen,decision:'preview'};if(mode===3)refresh();};
 worker.onerror=()=>{worker.terminate();$('status').textContent='Weight estimator failed';};worker.postMessage({vertices:d.vertices,faces:d.faces,weights:d.weights,index:i,ticket});});
 button('apply','Apply estimate',()=>{if(!proposal)return;const p=proposal;if(p.gen!==epoch||!edit.accept(p.ticket))p.decision='rejected: stale revision';
 else {change('weight.'+p.index,'solve'+(++seq),s=>s.weights[p.index]=p.next);p.decision='applied';}build();});}
 if(mode===5||mode===8)range('time','Absolute clip time (ms)',0,d.durationUs/1000,1,us/1000,n=>{us=n*1000;});
 if(mode===6)button('profile','Measure 630 sampled frames',()=>{const r=profile(d);operation=fmt({...r,units:'ms per host CPU mesh sample'});refresh();});
 if(mode===7)button('optimize','Prune straight-line keys',()=>{let n=0;change('keys.prune','act'+(++seq),s=>n=prune(s));operation='Pruned '+n+' key(s)';build();});
 if(mode===8){const x=$('time');x.addEventListener('pointerdown',()=>dragging=true);window.onpointerup=()=>dragging=false;
 button('audio','Start silent audio reference',async()=>{try{if(!audioContext){audioContext=new AudioContext();await audioContext.resume();audioStart=audioContext.currentTime;audioBaseline=us;}avLast={action:'reference started',scope:'Web Audio clock; no audio asset'};refresh();}catch(e){$('status').textContent=String(e);}});
 button('sync','Check AV drift',()=>{if(!audioContext){avLast={action:'no audio reference'};refresh();return;}
 const at=BigInt(Math.floor(((audioContext.currentTime-audioStart)*1e6+audioBaseline)%d.durationUs)),f=BigInt(us)*30000n/(1000000n*1001n);
 avLast=avSync(at,f,30000n,1001n,50000n,dragging);if(avLast.action==='seek'){us=Number(BigInt(avLast.targetFrame)*1000000n*1001n/30000n);x.value=us/1000;}refresh();});}
 if(mode===8)button('play','Play / stop',()=>{const token=++playing;isPlaying=!isPlaying;if(!isPlaying)return;const start=performance.now()-us/1000;
 const draw=t=>{if(token!==playing||mode!==8)return;us=Math.round(((t-start)*1000)%d.durationUs);$('time').value=us/1000;refresh();requestAnimationFrame(draw);};requestAnimationFrame(draw);});
 if(mode===9)button('bake','Export sampled pose stream',()=>save('lamb-baked.json',JSON.stringify(conversion(d))));
 refresh();}
names.forEach((n,i)=>{const b=dom('button',{textContent:n});b.dataset.index=i;b.onclick=()=>{mode=i;operation='';playing++;isPlaying=false;build();};$('nav').append(b);});
$('undo').onclick=()=>{edit.undo();build();};$('redo').onclick=()=>{edit.redo();build();};$('save').onclick=()=>save('lamb-edited.json',edit.export());
$('open').onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>4e6)throw Error('project exceeds budget');const token=++epoch,s=await f.text();if(token===epoch)importProject(s);}catch(ex){$('status').textContent=String(ex);}};
try{const token=epoch,r=await fetch('../fixtures/lab/lamb-rig.json');if(!r.ok)throw Error('fixture unavailable');const s=await r.text();if(epoch===token)importProject(s);}catch(ex){$('status').textContent=String(ex);}
