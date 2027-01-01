import {strict as assert} from 'node:assert';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {Editor,contours,flatten,trim,render} from './dist/vector-lab.js';
const original=readFileSync(new URL('../../fixtures/vector/tidal-seal.json',import.meta.url),'utf8');
const e=new Editor(original), before=e.export(),states={before:render(e.doc)},log=[];
const square=contours("M0 0 L50 0 L50 50 L0 50 Z")[0], length=p=>p.slice(1).reduce((a,b,i)=>a+Math.hypot(b[0]-p[i][0],b[1]-p[i][1]),0);
const halves=trim(flatten(square),.1,.6,.6);assert.equal(halves.length,2);assert.ok(Math.abs(length(halves[0])-60)<1e-10&&Math.abs(length(halves[1])-40)<1e-10);
assert.deepEqual(trim([[1,1],[1,1]],0,.5,0),[]);assert.deepEqual(trim([[0,0],[2,2]],.5,.5,0),[]);
assert.throws(()=>contours('M0 0 Q1 2 3 4 Z'));assert.throws(()=>contours('M0 0 L1 1'));assert.throws(()=>new Editor(original.replace('#71dfcd','#gggggg')));
assert.equal(contours(e.doc.path).length,3);const corrupt=e.doc;corrupt.extra.author='mutated';assert.equal(e.export(),before);
for(const [v,t] of [[4,0],[8,100],[10,700]])e.set('bend',v,t,'ear.drag');assert.equal(e.edits,2);
const ticket=e.revision;assert.ok(e.undo());assert.equal(e.doc.bend,8);assert.ok(!e.acceptAsync(ticket));assert.ok(e.undo());assert.equal(e.export(),before);
assert.ok(e.redo()&&e.redo());e.set('mask',54,720,'mask.drag');const edited=e.export();states.edited=render(e.doc);
assert.ok(e.undo());assert.equal(e.doc.mask,104);assert.ok(e.redo());const imported=new Editor(e.export());assert.equal(imported.export(),edited);states.roundtrip=render(imported.doc);
assert.notEqual(states.before,states.edited);assert.equal(states.edited,states.roundtrip);assert.deepEqual(imported.doc.extra,JSON.parse(original).extra);
e.undo();e.set('mask',94,800,'second');assert.equal(e.redo(),false);
const dir=process.argv[2];if(dir){mkdirSync(dir,{recursive:true});for(const [k,s] of Object.entries(states))writeFileSync(dir+'/'+k+'.svg',s);
 writeFileSync(dir+'/edited.json',edited+'\n');writeFileSync(dir+'/report.json',JSON.stringify({fixture:'tidal-seal',originalContours:3,trim:[...halves.map(length)],editHistory:2,staleResultRejected:true,untouchedExtension:true,semanticRoundTrip:true,frames:Object.keys(states)},null,2)+'\n');}
console.log('Case H: two holes, 60+40 perimeter units, two curve transactions, undo/redo and retained unknown data.');

const rendered=['before','after'].map(scope=>render(e.doc,0,scope)), ids=rendered.flatMap(s=>[...s.matchAll(/id="([^"]+)"/g)].map(x=>x[1]));
assert.equal(ids.length,6);assert.equal(new Set(ids).size,6);
for(const pane of rendered){const local=new Set([...pane.matchAll(/id="([^"]+)"/g)].map(x=>x[1]));
 for(const ref of pane.matchAll(/url\(#([^)]+)\)/g))assert.ok(local.has(ref[1]));}
assert.throws(()=>render(e.doc,0,"not a scope"));
