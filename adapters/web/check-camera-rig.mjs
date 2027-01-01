import assert from 'node:assert/strict';import {Rail,Director,shortest,project,swept,LensTimeline,parallaxPanPx} from './dist/camera-rig.js';
const rail=new Rail(),steps=Array.from({length:720},(_,i)=>Math.hypot(...rail.point(i/720).map((v,k)=>v-rail.point((i+1)/720)[k]))),mean=steps.reduce((a,b)=>a+b)/steps.length;
assert(Math.max(...steps.map(x=>Math.abs(x/mean-1)))<.01);const old=rail.point(.25);rail.edit(4);assert(Math.abs(old[0]-rail.point(.25)[0])>.5);
assert(Math.abs(shortest(.98,.02)-.04)<1e-12&&Math.abs(shortest(.02,.98)+.04)<1e-12);assert.equal(shortest(0,.5,-1),-.5);
const d=new Director(rail),base={dt:1/60,phase:0,look:[0,1,0],focus:4,fov:Math.PI/3},near={lo:[-.65,.4,1.6],hi:[.65,2.4,1.9]},far={lo:[-.5,.4,2.5],hi:[.5,2.4,2.7]};
let c=d.step({...base,walls:[far,near]});assert(c.hit!==null&&c.eye[2]<1.52);assert.deepEqual(c.velocity,[0,0,0]);
for(let i=1;i<70;i++){c=d.step({...base,shake:.06,shakeClock:i/60,walls:[near,far]});assert(c.eye[2]<1.52&&swept(base.look,c.eye,near)===null);}
let prev=c.boom;for(let i=0;i<70;i++){c=d.step(base);assert(c.boom>=prev);prev=c.boom;}assert(c.boom>.99);
c=d.step({...base,phase:.3,cut:true});assert.deepEqual(c.velocity,[0,0,0]);assert.deepEqual(project(base.look,c,16/9).slice(0,2),[.5,.5]);
const a=d.step({...base,offset:[0,4,0]});assert(a.right.every(Number.isFinite)&&Math.abs(a.up.reduce((z,v,j)=>z+a.right[j]*v,0))<1e-10);
assert.throws(()=>d.step({...base,walls:[{lo:[-1,0,-1],hi:[1,2,1]}]}),/no safe/);
const n=Rail.live;for(let i=0;i<100;i++){const r=new Rail(2);r.edit(3);r.dispose();r.dispose();assert.throws(()=>r.point(.2));}assert.equal(Rail.live,n);rail.dispose();assert.equal(Rail.live,0);console.log('camera: arc, poles, seam, shake collision, expiry and cold cut passed');
const track=(a,b)=>[{us:0,value:a},{us:1000000,value:b}];
const lens=new LensTimeline(track(1,.5),track(2,5),track(3,2));assert.deepEqual(lens.at(400000),{fov:.8,focus:3.2,dolly:2.6});assert.equal(lens.at(0).fov,1);
const fx=new Director(new Rail()),cam=fx.step({...base,offset:[0,0,4],cut:true}),
 p=[.2,1,0],right=c=>project(p,c,16/9)[0]*640;
const moved=fx.step({...base,offset:[0,0,4],look:[.1,1,0],cut:true});assert(Math.abs(right(moved)-right(cam)-parallaxPanPx(.1,4,base.fov,360))<1e-10);
assert.equal(parallaxPanPx(.1,2,1,360),2*parallaxPanPx(.1,4,1,360));assert.throws(()=>parallaxPanPx(1,0,1,360));fx.rail.dispose();
