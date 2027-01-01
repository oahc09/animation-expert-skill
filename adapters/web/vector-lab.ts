/** Owned vector IR. Strict SVG subset: absolute M/L/C/Z only; unsupported data never evaluated. */
export type V=[number,number]; type Seg={a:V,b:V,c:V,d:V};
export type Contour={start:V,segments:Seg[]};
export type Doc={version:1,path:string,mask:number,bend:number,ink:string,extra?:unknown};
const coord=(v:number)=>{if(!Number.isFinite(v)||Math.abs(v)>1e5)throw Error("coordinate out of range");return v;};
const mix=(a:V,b:V,t:number):V=>[a[0]*(1-t)+b[0]*t,a[1]*(1-t)+b[1]*t];
const dist=(a:V,b:V)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
export function contours(src:string):Contour[]{
 if(typeof src!=="string"||src.length>32768)throw Error("path budget");
 const re=/[MLCZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?/g,t:string[]=[];let at=0;
 for(const x of src.matchAll(re)){if(!/^[\s,]*$/.test(src.slice(at,x.index)))throw Error("unsupported path token");t.push(x[0]);at=x.index!+x[0].length;}
 if(!/^[\s,]*$/.test(src.slice(at))||t.length>8192)throw Error("unsupported path or budget");
 let i=0,p:V=[0,0],current:Contour|null=null;const out:Contour[]=[];
 const point=():V=>[coord(Number(t[i++])),coord(Number(t[i++]))];
 const line=(d:V)=>{current!.segments.push({a:p,b:mix(p,d,1/3),c:mix(p,d,2/3),d});p=d;};
 while(i<t.length){const cmd=t[i++];if(cmd==="M"){if(current)throw Error("open contour");p=point();current={start:p,segments:[]};}
 else if(!current)throw Error("M required");else if(cmd==="L")line(point());
 else if(cmd==="C"){const b=point(),c=point(),d=point();current.segments.push({a:p,b,c,d});p=d;}
 else if(cmd==="Z"){if(!current.segments.length)throw Error("empty contour");if(dist(p,current.start)>0)line(current.start);out.push(current);current=null;}
 else throw Error("unsupported command");}
 if(current||!out.length)throw Error("unclosed or missing contour");return out;
}
export function flatten(c:Contour, tol=.015):V[]{
 if(!(tol>0&&Number.isFinite(tol)))throw Error("curve tolerance");const points:V[]=[c.start];
 function split(s:Seg,depth:number){const {a,b,c,d}=s;
  if(dist(a,b)+dist(b,c)+dist(c,d)-dist(a,d)<=tol||depth===14){if(points.length>=131072)throw Error("flatten budget");points.push(d);return;}
  const ab=mix(a,b,.5),bc=mix(b,c,.5),cd=mix(c,d,.5),x=mix(ab,bc,.5),y=mix(bc,cd,.5),z=mix(x,y,.5);
  split({a,b:ab,c:x,d:z},depth+1);split({a:z,b:y,c:cd,d},depth+1);}
 c.segments.forEach(s=>split(s,0));return points;
}
export function trim(points:V[],from:number,to:number,offset:number):V[][]{
 if(![from,to,offset].every(Number.isFinite))throw Error("invalid trim");const lengths=[0];
 for(let i=1;i<points.length;i++)lengths.push(lengths[i-1]+dist(points[i-1],points[i]));
 const total=lengths[lengths.length-1],span=Math.min(1,Math.abs(to-from));if(!total||!span)return [];
 if(span===1)return [points.map(v=>[...v] as V)];
 const a=(((Math.min(from,to)+offset)%1+1)%1)*total,b=a+span*total;
 const ranges=b<=total?[[a,b]]:[[a,total],[0,b-total]];
 return ranges.flatMap(([s,e])=>{if(e-s<1e-11)return [];const line:V[]=[];
  for(let i=1;i<points.length;i++){const x=lengths[i-1],l=lengths[i]-x,lo=Math.max(s,x),hi=Math.min(e,x+l);if(!(hi>lo))continue;
   if(!line.length)line.push(mix(points[i-1],points[i],(lo-x)/l));line.push(mix(points[i-1],points[i],(hi-x)/l));}return line.length?[line]:[];});
}
const stable=(v:any):unknown=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
export function loadDoc(src:string):Doc{
 if(src.length>65536)throw Error("document budget");const o=JSON.parse(src);
 if(o.version!==1||!Number.isFinite(o.mask)||o.mask<20||o.mask>135||!Number.isFinite(o.bend)||Math.abs(o.bend)>15||
 !/^#[0-9a-f]{6}$/i.test(o.ink))throw Error("unsupported vector document");
 contours(o.path);return o;
}
type Key="mask"|"bend";type Edit={key:Key,from:number,to:number,time:number,gesture:string};
export class Editor{
 private state:Doc; private undoStack:Edit[]=[];private redoStack:Edit[]=[];revision=0;
 constructor(src:string){this.state=loadDoc(src);}
 get doc():Doc{return loadDoc(this.export());} export(){return JSON.stringify(stable(this.state));}
 get edits(){return this.undoStack.length;}
 set(key:Key,n:number,time:number,gesture:string){if(!Number.isFinite(time)||time<0)throw Error("edit time");
  const next=loadDoc(JSON.stringify({...this.state,[key]:n}));const old=this.state[key];if(old===n)return;
  const last=this.undoStack[this.undoStack.length-1];
  if(!this.redoStack.length&&last&&last.key===key&&last.gesture===gesture&&time>=last.time&&time-last.time<500){last.to=n;last.time=time;}
  else this.undoStack.push({key,from:old,to:n,time,gesture});
  this.state=next;this.redoStack=[];this.revision++;
 }
 undo(){const e=this.undoStack.pop();if(!e)return false;this.state={...this.state,[e.key]:e.from};this.redoStack.push(e);this.revision++;return true;}
 redo(){const e=this.redoStack.pop();if(!e)return false;this.state={...this.state,[e.key]:e.to};this.undoStack.push(e);this.revision++;return true;}
 acceptAsync(ticket:number){return ticket===this.revision;}
}
const n=(x:number)=>Number(x.toFixed(4)).toString();
export function render(d:Doc,phase=0,scope=""):string{
 if(!/^(?:[A-Za-z][A-Za-z0-9_-]{0,48})?$/.test(scope))throw Error("invalid SVG definition scope");
 const scoped=(name:string)=>scope?scope+"-"+name:name;
 // Only emit reconstructed numeric data, never raw incoming SVG or extensions.
 d=loadDoc(JSON.stringify(d));if(!Number.isFinite(phase))throw Error('phase');
 const cs=contours(d.path);
 const s=cs[0].segments.find(s=>dist(s.a,s.b)+dist(s.b,s.c)+dist(s.c,s.d)>dist(s.a,s.d)+.01);
 if(s)s.b=[s.b[0]+d.bend,s.b[1]];
 const path=cs.map(c=>"M"+c.start.map(n).join(" ")+" "+c.segments.map(s=>"C"+[...s.b,...s.c,...s.d].map(n).join(" ")).join(" ")+" Z").join(" ");
 const trimPath=trim(flatten(cs[0]),.1,.6,.6+phase).map(l=>l.map((p,i)=>(i?"L":"M")+p.map(n).join(" ")).join(" ")).join(" ");
 return '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160"><defs><radialGradient id="'+scoped("bg")+'"><stop stop-color="#23485d"/><stop offset="1" stop-color="#071728"/></radialGradient><linearGradient x2=".65" y2="1" id="'+scoped("gem")+'"><stop stop-color="#f6eca6"/><stop offset=".45" stop-color="'+d.ink+'"/><stop offset="1" stop-color="#3450a8"/></linearGradient><mask id="'+scoped("m")+'" maskUnits="userSpaceOnUse" x="0" y="0" width="160" height="160"><rect width="160" height="160" fill="white"/><path d="M110 0 L160 0 L160 160 L'+n(d.mask)+' 160Z" fill="#555"/></mask></defs><rect width="160" height="160" rx="12" fill="url(#'+scoped("bg")+')"/><g fill="none" stroke="#345368"><circle cx="80" cy="80" r="66"/><circle cx="80" cy="80" r="61" stroke-dasharray="1 5"/></g><g mask="url(#'+scoped("m")+')"><path d="'+path+'" fill="url(#'+scoped("gem")+')" fill-rule="evenodd"/><path d="'+trimPath+'" stroke="#fff4ba" stroke-width="2.5" stroke-linecap="round" fill="none"/></g><g fill="#beeadf"><circle cx="80" cy="14" r="2"/><circle cx="22" cy="113" r="1.5"/><circle cx="138" cy="113" r="1.5"/></g></svg>';
}
