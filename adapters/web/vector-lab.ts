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

/** Data-only expression tree, bounded per property. Runtime functions or source code are not accepted. */
export function scalarExpression(root:unknown,time:number):number {
 if(!Number.isFinite(time))throw Error("nonfinite time");
 let budget=64;
 function visit(v:unknown,depth:number):number {
  if(depth>8||--budget<0)throw Error("expression budget");
  const finite=(n:number)=>{if(!Number.isFinite(n)||Math.abs(n)>1e8)throw Error("expression range");return n;};
  if(typeof v==="number")return finite(v);
  if(!Array.isArray(v))throw Error("expression array required");
  const op=v[0],size=op==="time"?0:op==="sin"||op==="cos"?1:op==="add"||op==="mul"?2:op==="clamp"?3:-1;
  if(size<0||v.length!==size+1)throw Error("unknown expression or arity");
  const a=v.slice(1).map(x=>visit(x,depth+1));
  if(op==="clamp"&&a[1]>a[2])throw Error("inverted clamp");
  return finite(op==="time"?time:op==="sin"?Math.sin(a[0]):op==="cos"?Math.cos(a[0]):op==="mul"?a[0]*a[1]:op==="add"?a[0]+a[1]:Math.max(a[1],Math.min(a[2],a[0])));
 }
 return visit(root,0);
}
/** Trim without inventing a bridge between disconnected rings. Each returned segment records its source. */
export function trimCompound(parts:V[][],from:number,to:number,offset:number,mode:"each"|"global") {
 if(mode!=="global"&&mode!=="each")throw Error("unknown trim mode");
 if(![from,to,offset].every(Number.isFinite)||parts.length>128)throw Error("invalid compound trim");
 const lens=parts.map(p=>p.reduce((sum,q,i)=>sum+(i?dist(p[i-1],q):0),0));
 if(mode==="each")return parts.flatMap((p,i)=>trim(p,from,to,offset).map(points=>({contour:i,points})));
 const total=lens.reduce((x,y)=>x+y,0),span=Math.min(1,Math.abs(to-from));if(!total||!span)return [];
 const at=span===1?0:(((Math.min(from,to)+offset)%1+1)%1)*total,end=at+span*total;
 const spans=end<=total?[[at,end]]:[[at,total],[0,end-total]];
 const out:{contour:number,points:V[]}[]=[];
 for(const [low,high] of spans){let base=0;
  for(let i=0;i<parts.length;i++){const l=lens[i],a=Math.max(low,base),b=Math.min(high,base+l);
   if(b-a>1e-10)for(const points of trim(parts[i],(a-base)/l,(b-base)/l,0))out.push({contour:i,points}); base+=l;}}
 return out;
}
export type MaskBand={mode:"alpha"|"luminance",x:unknown,width:unknown,color:[number,number,number],opacity:unknown};
/** Compile explicitly ordered, intersecting masks into isolated SVG definitions. Time is in seconds. */
export function maskedCard(bands:MaskBand[],time:number):string {
 if(!Array.isArray(bands)||bands.length>16)throw Error("mask stack budget");
 let defs="",open="",close="";
 bands.forEach((b,i)=>{if(!b||!["alpha","luminance"].includes(b.mode)||!Array.isArray(b.color)||b.color.length!==3||
 b.color.some(c=>!Number.isInteger(c)||c<0||c>255))throw Error("bad mask band");
 const x=scalarExpression(b.x,time),w=scalarExpression(b.width,time),o=scalarExpression(b.opacity,time);
 if(w<0||o<0||o>1)throw Error("invalid evaluated mask");
 defs+='<mask id="b'+i+'" x="0" y="0" width="128" height="32" maskUnits="userSpaceOnUse" maskContentUnits="userSpaceOnUse" color-interpolation="sRGB" style="mask-type:'+b.mode+'"><rect x="'+n(x)+'" width="'+n(w)+'" height="32" fill="rgb('+b.color.join(",")+')" fill-opacity="'+n(o)+'"/></mask>';
 open+='<g mask="url(#b'+i+')">';close+='</g>';});
 return '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="32"><defs>'+defs+'</defs>'+open+'<rect width="128" height="32" fill="rgb(192,96,48)" fill-opacity=".8"/>'+close+'</svg>';
}

/** Isolate paint identity from geometry. A stop edit must not reuse the previous paint; limit storage. */
export class GradientBank {
 private m=new Map<string,string>();hits=0;misses=0;evictions=0;
 constructor(readonly capacity=32){if(!Number.isInteger(capacity)||capacity<1||capacity>512)throw Error("gradient cache budget");}
 definition(kind:"linear"|"radial",stops:[number,string][]):string {
  if(!["linear","radial"].includes(kind)||!Array.isArray(stops)||stops.length<2||stops.length>64||
   stops.some(([at,c],i)=>!Number.isFinite(at)||at<0||at>1||(i>0&&at<stops[i-1][0])||!/^#[0-9a-f]{6}$/i.test(c)))throw Error("invalid gradient");
  const k=JSON.stringify([kind,stops]),s=this.m.get(k);
  if(s!==undefined){this.hits++;this.m.delete(k);this.m.set(k,s);return s;}
  this.misses++;const tag=kind==="linear"?"linearGradient":"radialGradient";
  const coords=kind==="linear"?'x1="0" y1="0" x2="128" y2="0"':'cx="64" cy="16" r="64"';
  const data='<'+tag+' id="paint" gradientUnits="userSpaceOnUse" color-interpolation="sRGB" '+coords+'>'+stops.map(([x,c])=>'<stop offset="'+n(x)+'" stop-color="'+c+'"/>').join("")+'</'+tag+'>';
  if(this.m.size>=this.capacity){this.m.delete(this.m.keys().next().value!);this.evictions++;}this.m.set(k,data);return data;
 }
}

/** Curved vector track; keep cubic control points editable in the compiled stroke. */
const speed=(q:Seg,t:number)=>{const u=1-t;return Math.hypot(...([0,1].map(i=>3*(u*u*(q.b[i]-q.a[i])+2*u*t*(q.c[i]-q.b[i])+t*t*(q.d[i]-q.c[i])))));};
function lenTo(q:Seg,t:number){if(t<=0)return 0;const f=(t:number)=>speed(q,t);
 const sim=(a:number,b:number,fa:number,fc:number,fb:number)=>(b-a)*(fa+4*fc+fb)/6;
 function rec(a:number,b:number,fa:number,fc:number,fb:number,S:number,eps:number,d:number):number{const c=(a+b)/2,m=f((a+c)/2),n=f((c+b)/2),L=sim(a,c,fa,m,fc),R=sim(c,b,fc,n,fb),delta=L+R-S;
 return d===0||Math.abs(delta)<=15*eps?L+R+delta/15:rec(a,c,fa,m,fc,L,eps/2,d-1)+rec(c,b,fc,n,fb,R,eps/2,d-1);}
 const a=f(0),c=f(t/2),b=f(t);return rec(0,t,a,c,b,sim(0,t,a,c,b),1e-7,14);}
function atArc(q:Seg,s:number,total:number){if(s<=0)return 0;if(s>=total)return 1;
 let lo=0,hi=1,t=s/total;for(let i=0;i<28;i++){const err=lenTo(q,t)-s;if(Math.abs(err)<1e-7)return t;if(err>0)hi=t;else lo=t;
 const derivative=speed(q,t),newton=derivative>1e-10?t-err/derivative:NaN;t=newton>lo&&newton<hi?newton:(lo+hi)*.5;}return t;}
function slice(q:Seg,s:number,e:number):Seg {const split=(q:Seg,t:number):[Seg,Seg]=>{const a=mix(q.a,q.b,t),b=mix(q.b,q.c,t),c=mix(q.c,q.d,t),d=mix(a,b,t),f=mix(b,c,t),v=mix(d,f,t);return [{a:q.a,b:a,c:d,d:v},{a:v,b:f,c,d:q.d}];};
 return split(split(q,e)[0],s/e)[1];}
export class VectorTrack {
 private items:{i:number,q:Seg,n:number}[];readonly length:number;
 constructor(readonly rings:Contour[]){if(rings.reduce((n,c)=>n+c.segments.length,0)>2048)throw Error("curve track budget");
 this.items=rings.flatMap((c,i)=>c.segments.map(q=>({i,q,n:lenTo(q,1)})));this.length=this.items.reduce((n,q)=>n+q.n,0);}
 trim(from:number,to:number,offset:number):{contour:number,curve:Seg}[]{if(![from,to,offset].every(Number.isFinite))throw Error("invalid interval");
 const L=this.length,W=Math.min(1,Math.abs(to-from));if(!L||!W)return [];
 const a=W===1?0:(((Math.min(from,to)+offset)%1+1)%1)*L,e=a+W*L,out:{contour:number,curve:Seg}[]=[];
 for(const [u,v] of e<=L?[[a,e]]:[[a,L],[0,e-L]]){let b=0;for(const {i,q,n} of this.items){const s=Math.max(0,u-b),h=Math.min(n,v-b);if(h-s>1e-10)out.push({contour:i,curve:slice(q,atArc(q,s,n),atArc(q,h,n))});b+=n;}}return out;}
}
