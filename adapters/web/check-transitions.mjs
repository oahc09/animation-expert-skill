import assert from 'node:assert/strict';
import {ClockMap,compile,stagger,Quintic,spring,flip,rectFromAnchor,WindowTransition} from './dist/transitions.js';
const near=(a,b,eps=1e-8)=>assert.ok(Math.abs(a-b)<=eps,`${a} != ${b}`);
const duration=spans=>spans.reduce((end,n)=>n.end>end?n.end:end,0n);
assert.equal(duration(compile([{id:'c',duration:100n,after:['b']},{id:'b',duration:100n,after:['a']},{id:'a',duration:100n}])),300n);
assert.equal(duration(compile(['a','b','c'].map(id=>({id,duration:100n})))),100n);
assert.equal(stagger([100n,100n,100n],25n),150n);
assert.equal(stagger([10n,10n,10n],25n),60n);
assert.equal(stagger([10n,10n,10n],25n,true),75n);
assert.throws(()=>compile([{id:'a',duration:1n,after:['b']},{id:'b',duration:1n,after:['a']}]),/a -> b -> a/);
assert.throws(()=>compile([{id:'a',duration:2n,writes:['x']},{id:'b',duration:2n,writes:['x'],offset:1n}]),/overlapping/);
const clock=new ClockMap(),large=1n<<55n;clock.seek(large,4n);
clock.setRate(large+4n,-3n,2n);assert.equal(clock.sample(large+4n),8n);
assert.equal(clock.sample(large+6n),5n);clock.setRate(large+6n,0n);assert.equal(clock.sample(large+10000000n),5n);
clock.setRate(large+10000000n,1n);assert.equal(clock.sample(large+10000003n),8n);
const curve=new Quintic(2,{x:2,v:3,a:-4},{x:8,v:-1,a:2});
for(const [t,truth] of [[0,[2,3,-4]],[2,[8,-1,2]]]) {let q=curve.sample(t);[q.x,q.v,q.a].forEach((x,i)=>near(x,truth[i]));}
near(spring(1,0,0,10,1,.1).x,2/Math.E);
for(const z of [.2,1-1e-6,1,1+1e-6,2]){
    // Independent fixed-step fourth-order Runge-Kutta oracle to t=.1.
    let x=1,v=0;const h=.0001,force=(a,b)=>-100*a-20*z*b;
    for(let i=0;i<1000;i++){
        let a=force(x,v),b=force(x+h*v/2,v+h*a/2),c=force(x+h*(v+h*a/2)/2,v+h*b/2),d=force(x+h*(v+h*b/2),v+h*c);
        x+=h*(v+2*(v+h*a/2)+2*(v+h*b/2)+(v+h*c))/6;v+=h*(a+2*b+2*c+d)/6;
    }
    const q=spring(1,0,0,10,z,.1);near(q.x,x,1e-8);near(q.v,v,1e-8);
}
assert.throws(()=>new Quintic(0,{x:0,v:0,a:0},{x:1,v:0,a:0}));
near(rectFromAnchor(120,100,40+.25*(200-40),40,.5).x,80);
let count=0;
for(const [w,h] of [[200,360],[360,200]])for(const anchor of [0,.5,1])for(const stop of ['complete','cancel']){
    for(const at of [.1,.5,.9]){
        const from=rectFromAnchor(120,150,40,40,anchor), to=rectFromAnchor(120,150,w,h,anchor);
        const tr=new WindowTransition(from,to,1), before=tr.snapshot(at);
        const changed={...to,x:to.x+6,y:to.y+8,w:to.w+8};let epoch=tr.retarget(at,changed,.16,stop);
        const after=tr.snapshot(at);
        for(let i=0;i<4;i++)for(let prop of ['x','v','a'])near(before.values[i][prop],after.values[i][prop],1e-8);
        assert.equal(tr.ready(epoch-1),false);assert.equal(after.owner,'proxy');
        assert.equal(tr.snapshot(at+.016).owner,'proxy');
        assert.equal(tr.ready(epoch),stop==='complete');
        assert.equal(tr.snapshot(at+.032).owner,stop==='complete'?'window':'proxy');
        assert.equal(tr.finish(at+.16,epoch),stop);assert.equal(tr.finish(at+.17,epoch),null);
        count++;
    }
}
assert.equal(count,36);assert.throws(()=>flip({x:0,y:0,w:1,h:1},{x:0,y:0,w:0,h:1}));
console.log('36 interrupt/retarget runs preserve C2 geometry and one content owner; schedule, exact clock and independent RK4 pass (host only).');
