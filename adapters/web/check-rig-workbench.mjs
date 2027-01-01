import {strict as a} from 'node:assert';import {readFileSync} from 'node:fs';import {RigDesk,read,pose,prune,compare,trajectory,conversion,avSync} from './dist/rig-workbench.js';
const src=readFileSync(new URL('../../fixtures/lab/lamb-rig.json',import.meta.url),'utf8'),e=new RigDesk(src),start=e.export();
for(const [t,x] of [[0,4],[100,8],[700,10]])e.change('pivot','drag',t,d=>d.pivot[0]=x);
a.equal(e.count,2);a.equal(e.d.pivot[0],10);const ticket=e.revision;a(e.undo());a(!e.accept(ticket));a.equal(e.d.pivot[0],8);a(e.undo());a.equal(e.export(),start);a(e.redo()&&e.redo());
e.undo();e.change('pivot','new gesture',750,d=>d.pivot[0]=12);a(!e.redo());
const s=read(start),q=read(start);a.equal(prune(q),1);for(let t=0;t<=s.durationUs;t+=1000)a(compare(pose(s,t),pose(q,t)).max<1e-12);
a(trajectory(s,0).path.length===25);const o=conversion(s);a.equal(o.frames.length,25);a.deepEqual(o.frames.at(-1).vertices,pose(s,s.durationUs));a.throws(()=>read(JSON.stringify(o)));a.deepEqual(e.d.studioExtras,s.studioExtras);
for(const p of [v=>v.weights[0]=2,v=>v.faces[0]=[0,1,999999],v=>v.keys[1].us=0,v=>v.keys[0].curve=[-1,0,1,1]]){const c=read(start);p(c);a.throws(()=>read(JSON.stringify(c)));}
console.log('rig authoring: history, stale tickets, branch redo, 1001 optimizer frames, baked stream, invalid imports');
a.deepEqual(avSync(10019n,0n,30000n,1001n,50000n),{driftUs:10019,action:'observe',targetFrame:0});
a.equal(avSync(1001000n,0n,30000n,1001n,50000n).targetFrame,30);
a.equal(avSync(1001000n,0n,30000n,1001n,50000n,true).action,'observe');
a.equal(avSync(100100000000n,3000000n,30000n,1001n,1000n).driftUs,0);
