/** Morph-only VRM 1 expression controller. Works with raw expression metadata, not a vendor runtime instance. */
const sets={Blink:new Set(['blink','blinkLeft','blinkRight']),Mouth:new Set(['aa','ih','ou','ee','oh']),LookAt:new Set(['lookLeft','lookRight','lookUp','lookDown'])};
const unit=x=>{if(typeof x!=='number'||!Number.isFinite(x))throw Error('finite input required');return Math.min(1,Math.max(0,x));};
export function expressionFrame(expressions,input){
 const table=Object.assign(Object.create(null),expressions.preset);for(const [k,v] of Object.entries(expressions.custom??{})){if(Object.hasOwn(table,k))throw Error('duplicate expression '+k);table[k]=v;}
 const raw=Object.create(null), groups={Blink:1,Mouth:1,LookAt:1};
 for(const id of Object.keys(input))if(!Object.hasOwn(table,id))throw Error('unknown expression '+id);
 for(const [n,def] of Object.entries(table)){
  if((def.materialColorBinds?.length??0)||(def.textureTransformBinds?.length??0))throw Error('outside morph-only profile: '+n);
  const w=unit(input[n]??0);raw[n]=def.isBinary?(w>.5?1:0):w;
  for(const g of Object.keys(sets)){
   const type=def['override'+g]??'none';if(!['none','block','blend'].includes(type))throw Error('unknown override '+g);
   if(type==='block'&&raw[n]>0)groups[g]=0;
   else if(type==='blend')groups[g]=Math.max(0,groups[g]-raw[n]);
  }
 }
 const effective=Object.create(null),weights=Object.create(null);
 for(const [n,def] of Object.entries(table)){
  let m=1;for(const [g,names] of Object.entries(sets))if(names.has(n))m*=groups[g];
  const w=def.isBinary&&m<1?0:raw[n]*m;effective[n]=w;
  for(const b of def.morphTargetBinds??[]){
   if(!Number.isSafeInteger(b.node)||b.node<0||!Number.isSafeInteger(b.index)||b.index<0||!Number.isFinite(b.weight)||b.weight<0||b.weight>1)throw Error('invalid morph binding '+n);
   const key=b.node+':'+b.index;weights[key]=(weights[key]??0)+b.weight*w;
  }
 }
 return {groups,effective,weights};
}
/** Map signed request to human-anatomical left and right eye, independent of camera mirror. Degrees. */
export function eyeAngles(look,yaw,pitch){
 if(look.type!=='bone'||![yaw,pitch].every(Number.isFinite))throw Error('bone look-at with finite angles required');
 const map=(v,m)=>{if(!m||!(m.inputMaxValue>0)||!Number.isFinite(m.inputMaxValue)||!Number.isFinite(m.outputScale)||m.outputScale<0)throw Error('invalid gaze range');return Math.sign(v)*Math.min(1,Math.abs(v)/m.inputMaxValue)*m.outputScale;};
 const p=map(pitch,pitch<0?look.rangeMapVerticalDown:look.rangeMapVerticalUp);
 const toEye=(inner)=>({yaw:map(yaw,inner?look.rangeMapHorizontalInner:look.rangeMapHorizontalOuter),pitch:p});
 return {left:toEye(yaw<0),right:toEye(yaw>=0)};
}
const qUnit=q=>{if(!Array.isArray(q)||q.length!==4||!q.every(Number.isFinite)||Math.abs(Math.hypot(...q)-1)>1e-5)throw Error('unit quaternion required');return q;};
const inv=([x,y,z,w])=>[-x,-y,-z,w];
const mul=([x,y,z,w],[a,b,c,d])=>[w*a+x*d+y*c-z*b,w*b-x*c+y*d+z*a,w*c+x*b-y*a+z*d,w*d-x*a-y*b-z*c];
/** VRM1 forward +Z resting face. Array quaternions are [x,y,z,w]. The rest basis stays fixed across frames. */
export function eyeRotations(restParentWorld,restLocal,{yaw,pitch}){
 qUnit(restParentWorld);qUnit(restLocal);if(![yaw,pitch].every(Number.isFinite))throw Error('finite eye angles required');
 const x=pitch*Math.PI/360,y=yaw*Math.PI/360;
 const normalized=mul([0,Math.sin(y),0,Math.cos(y)],[Math.sin(x),0,0,Math.cos(x)]);
 return {normalized,raw:mul(mul(mul(inv(restParentWorld),normalized),restParentWorld),restLocal)};
}
/** Project policy (not a VRM requirement): express facial AU values with this asset's authored presets. */
export function faceMixerChannels(morph){
 const entries=['blinkL','blinkR','jawOpen','lipRound','smile','gazeX','gazeY'];
 if(entries.some(k=>!Number.isFinite(morph[k])))throw Error('missing finite face channel');
 return {input:{blinkLeft:unit(morph.blinkL),blinkRight:unit(morph.blinkR),happy:unit(morph.smile),aa:unit(morph.jawOpen),ou:unit(morph.lipRound)},yaw:90*Math.max(-1,Math.min(1,morph.gazeX)),pitch:90*Math.max(-1,Math.min(1,morph.gazeY))};
}
