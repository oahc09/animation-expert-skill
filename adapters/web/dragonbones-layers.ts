/** Source-local translation offsets for one target bone, at one sampled time.
 * Same-level states share the incoming budget, not a serial sequence of lerps.
 * This explicit DragonBones profile does not override generic TrackMixer or claim full vendor compatibility.
 */
export type TranslationState={id:string,level:number,weight:number,values:Readonly<Record<string,number>>};
export function dragonBonesLayerBudget(items:readonly TranslationState[],channels:readonly string[]=['x','y']){
 if(channels.length!==2||channels[0]!=='x'||channels[1]!=='y')throw Error('only paired translation XY is defined');
 const names=new Set<string>(),values={x:0,y:0},trace:{id:string,level:number,incoming:number,effective:number}[]=[];
 for(const p of items){
  if(!p.id||names.has(p.id)||!Number.isSafeInteger(p.level)||!Number.isFinite(p.weight)||p.weight<0||p.weight>1||
     !Number.isFinite(p.values.x)||!Number.isFinite(p.values.y)||Object.keys(p.values).length!==2)throw Error('invalid translation state');
  names.add(p.id);
 }
 const sorted=[...items].sort((a,b)=>b.level-a.level);let budget=1;
 for(let i=0;i<sorted.length;){
  const level=sorted[i].level;let used=0;
  do{
   const s=sorted[i++],effective=budget*s.weight;
   const nx=values.x+effective*s.values.x,ny=values.y+effective*s.values.y;
   if(!Number.isFinite(nx)||!Number.isFinite(ny))throw Error('unrepresentable result');
   values.x=nx;values.y=ny;used+=effective;trace.push({id:s.id,level,incoming:budget,effective});
  }while(i<sorted.length&&sorted[i].level===level);
  // Only the NEXT level is clamped, not the weights of same-level neighbours.
  budget=Math.max(0,budget-used);
 }
 return {values,trace};
}
