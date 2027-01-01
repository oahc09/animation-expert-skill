import assert from 'node:assert/strict';
import {writeFileSync,mkdirSync} from 'node:fs';
import {contours,flatten,trimCompound,scalarExpression,maskedCard,GradientBank,VectorTrack} from './dist/vector-lab.js';
const l=pts=>pts.slice(1).reduce((a,q,i)=>a+Math.hypot(q[0]-pts[i][0],q[1]-pts[i][1]),0),sum=x=>x.reduce((s,a)=>s+l(a.points),0);
const parts=[[[0,0],[20,0]],[[50,10],[50,10]],[[120,10],[180,10]]];
let r=trimCompound(parts,0,.5,0,'global');assert.deepEqual(r.map(x=>x.contour),[0,2]);assert.equal(sum(r),40);assert.equal(r[1].points[1][0],140);
r=trimCompound(parts,.5,0,0,'each');assert.equal(sum(r),40);assert.equal(r[1].points[1][0],150);
const square=flatten(contours('M0 0 L50 0 L50 50 L0 50 Z')[0]);const wrapping=trimCompound([square],.1,.6,.6,'global').map(x=>l(x.points));assert.ok(wrapping.every((x,i)=>Math.abs(x-[60,40][i])<1e-8));
assert.equal(trimCompound(parts,.2,.2,0,'each').length,0);assert.equal(trimCompound([[[0,0],[0,0]]],0,1,0,'global').length,0);
assert.equal(scalarExpression(['clamp',['add',1,['mul',['time'],5]],0,9],5),9);assert.throws(()=>scalarExpression(['eval',1],0));assert.throws(()=>scalarExpression(['clamp',1,9,0],0));
for(const f of [x=>['sin',x],x=>['add',x,x]]){let e=1;for(let i=0;i<8;i++)e=f(e);if(f(e)[0]==='sin')e=f(e);assert.throws(()=>scalarExpression(e,0),/budget/);}
const dir=process.argv[2];mkdirSync(dir,{recursive:true});
const track=new VectorTrack(contours('M0 0 C0 0 0 0 100 0 L0 0 Z')); const half=track.trim(0,.25,0)[0];
assert.ok(Math.abs(half.curve.d[0]-50)<1e-6);assert.equal(track.length,200);
const curveSrc='M2 3 C100 130 -55 155 139 23 C40 -10 180 96 2 3 Z',curved=new VectorTrack(contours(curveSrc));
const draw=segs=>segs.map(({curve:q})=>'M'+q.a.join(' ')+' C'+[...q.b,...q.c,...q.d].join(' ')).join(' ');
const curveResult={original:curveSrc,half:draw(curved.trim(.1,.6,.6)),length:curved.length};
writeFileSync(dir+'/curve.json',JSON.stringify(curveResult));
const a={mode:'alpha',x:['mul',12,['time']],width:64,color:[0,0,0],opacity:.5},b={mode:'luminance',x:32,width:80,color:[128,128,128],opacity:.75};
const records=[];for(const t of [0,1,2])for(const [mode,stack] of Object.entries({plain:[],alpha:[a],luma:[b],both:[a,b],reverse:[b,a]})){
 const name=mode+'-'+t;writeFileSync(dir+'/'+name+'.svg',maskedCard(stack,t));records.push({name,t,mode});}
const bank=new GradientBank(2),stopsA=[[0,'#f02040'],[1,'#2050e0']],stopsB=[[0,'#209040'],[1,'#d05020']];const gradients=[];
for(const [kind,stops] of [['linear',stopsA],['linear',stopsB],['linear',stopsA],['radial',stopsB],['radial',stopsB]]){
 const name='gradient-'+gradients.length,s=bank.definition(kind,stops);writeFileSync(dir+'/'+name+'.svg','<svg xmlns="http://www.w3.org/2000/svg" width="128" height="32"><defs>'+s+'</defs><rect width="128" height="32" fill="url(#paint)"/></svg>');gradients.push({kind,stops,name});}
assert.deepEqual([bank.hits,bank.misses,bank.evictions],[2,3,1]);assert.throws(()=>bank.definition('linear',[[.8,'#000001'],[.2,'#ffffff']]));
writeFileSync(dir+'/inputs.json',JSON.stringify({records,wrapping,globalLength:40,eachLength:40,gradients,paintCache:{hits:bank.hits,misses:bank.misses,evictions:bank.evictions}},null,2));
