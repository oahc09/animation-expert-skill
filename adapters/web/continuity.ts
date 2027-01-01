import {Quintic,spring} from './transitions.js';
type Kind='hermite'|'minimumJerk'|'minimumSnap';
const fall=(n:number,k:number)=>{let v=1;for(let i=0;i<k;i++)v*=n-i;return v;};
function solve(a:number[][]):number[] {
    for(let i=0;i<a.length;i++){
        let p=i;for(let j=i+1;j<a.length;j++)if(Math.abs(a[j][i])>Math.abs(a[p][i]))p=j;
        if(Math.abs(a[p][i])<1e-12)throw Error('singular endpoint system');
        [a[i],a[p]]=[a[p],a[i]];const pivot=a[i][i];for(let j=i;j<=a.length;j++)a[i][j]/=pivot;
        for(let k=0;k<a.length;k++)if(k!==i){const s=a[k][i];for(let j=i;j<=a.length;j++)a[k][j]-=s*a[i][j];}
    }return a.map(r=>r[a.length]);
}
/** Unique minimum integral of squared derivative of order m for fixed endpoint jets 0..m-1. */
export class JetCurve {
    readonly c:number[];readonly m:number;
    constructor(kind:Kind,readonly seconds:number,left:readonly number[],right:readonly number[]){
        const m=this.m=kind==='hermite'?2:kind==='minimumJerk'?3:4;
        if(!(seconds>0)||!Number.isFinite(seconds)||left.length!==m||right.length!==m||![...left,...right].every(Number.isFinite))throw Error('invalid finite endpoint jets or duration');
        const a=left.map((v,i)=>v*seconds**i/fall(i,i));const system=right.map((v,k)=>[
            ...Array.from({length:m},(_,j)=>fall(m+j,k)),v*seconds**k-a.reduce((tot,x,j)=>tot+(j<k?0:fall(j,k)*x),0)]);
        this.c=[...a,...solve(system)];
    }
    derivative(t:number,k=0):number{
        if(!Number.isFinite(t)||!Number.isInteger(k)||k<0||k>7)throw Error('derivative order/time');
        const u=Math.max(0,Math.min(1,t/this.seconds));let val=0;
        for(let j=this.c.length-1;j>=k;j--)val=val*u+this.c[j]*fall(j,k);
        return val/this.seconds**k;
    }
    jet(t:number){return [0,1,2,3].map(k=>this.derivative(t,k));}
    // Return exact integral without numerical time sampling.
    energy(k=this.m):number{
        if(!Number.isInteger(k)||k<1||k>7)throw Error('derivative order');
        let sum=0;for(let i=k;i<this.c.length;i++)for(let j=k;j<this.c.length;j++)
            sum+=this.c[i]*this.c[j]*fall(i,k)*fall(j,k)/(i+j-2*k+1);
        return sum/this.seconds**(2*k-1);
    }
}
export function classify(id:string,a:readonly number[],b:readonly number[],tolerances:readonly number[],exception?:'teleport'|'discrete'){
    if(!id||a.length!==4||b.length!==4||tolerances.length!==4||![...a,...b,...tolerances].every(Number.isFinite)||tolerances.some(v=>v<0))throw Error('jet or tolerance');
    const errors=a.map((v,k)=>Math.abs(v-b[k]));const bad=errors.findIndex((v,k)=>v>tolerances[k]);
    return {id,errors,grade:exception?'EXEMPT':bad===-1?'C3':bad===0?'DISCONTINUOUS':('C'+(bad-1)),
        firstBroken:bad===-1?null:['position','velocity','acceleration','jerk'][bad],exception:exception??null};
}
// Use the same shared curve/spring as WindowTransition, never substitute a separate test implementation.
export {Quintic,spring};
