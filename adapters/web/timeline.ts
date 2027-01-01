export function micros(raw: string): bigint {
    if (!/^-?[0-9]+$/.test(raw)) throw new TypeError("decimal microseconds required");
    const n = BigInt(raw);
    if (BigInt.asIntN(64,n) !== n) throw new RangeError("int64 microseconds");
    return n;
}

export class Timeline {
    readonly marks: bigint[];
    constructor(readonly duration: bigint, marks: bigint[]) {
        if (duration <= 0n || marks.some(m => m < 0n || m >= duration))
            throw new RangeError("duration or event out of range");
        this.marks = [...marks].sort((a,b) => a < b ? -1 : a > b ? 1 : 0);
    }
    map(t: bigint) {
        let phase = t % this.duration;
        if (phase < 0n) phase += this.duration;
        return {loop:(t-phase)/this.duration,phase};
    }
    events(from: bigint,to: bigint,limit=256) {
        if (!Number.isSafeInteger(limit) || limit < 0) throw new RangeError("event limit");
        const forward = from <= to;
        const size = BigInt(this.marks.length);
        const rank = (t:bigint) => {
            const p=this.map(t);
            return p.loop*size+BigInt(bound(this.marks,p.phase,forward));
        };
        const fromRank=rank(from),toRank=rank(to);
        const total=forward ? toRank-fromRank : fromRank-toRank;
        const hits:bigint[]=[];
        for(let n=0;n<limit && BigInt(n)<total;n++){
            const ordinal = fromRank+(forward ? BigInt(n) : -1n-BigInt(n));
            const slot=(ordinal%size+size)%size;
            hits.push(((ordinal-slot)/size)*this.duration+this.marks[Number(slot)]);
        }
        return {hits,total,merged:total>BigInt(hits.length)};
    }
}

/** Insertion rank. Equality belongs on the right only for a forward arrival. */
function bound(arr:readonly bigint[],t:bigint,upper:boolean) {
    let lo=0,hi=arr.length;
    while(lo<hi){const m=lo+Math.floor((hi-lo)/2);
        if(upper ? arr[m]<=t : arr[m]<t)lo=m+1;else hi=m;
    }return lo;
}

export class ScalarTrack {
    constructor(readonly times: bigint[], readonly values: number[],
                readonly mode: "STEP"|"LINEAR"|"CUBICSPLINE",
                readonly incoming: number[]=[],readonly outgoing: number[]=[]) {
        if (!times.length || values.length!==times.length ||
            times.some((t,i) => i>0 && times[i-1]>=t) ||
            (mode==="CUBICSPLINE" && (incoming.length!==times.length || outgoing.length!==times.length)) ||
            ![...values,...incoming,...outgoing].every(Number.isFinite))
            throw new RangeError("invalid scalar track");
    }
    sample(t:bigint) {
        return this.sampleAt(t,bound(this.times,t,true));
    }
    /** Independent cursor with detached key arrays. No implicit shared playback state. */
    cursor() {
        const copy=new ScalarTrack([...this.times],[...this.values],this.mode,[...this.incoming],[...this.outgoing]);
        let i=0,last:bigint|undefined;
        return (t:bigint)=>{
            // Normal playback advances one key at a time; a long jump or a reverse seek is logarithmic.
            if(last===undefined || t<last || (i+8<copy.times.length && copy.times[i+8]<=t)) i=bound(copy.times,t,true);
            else while(i<copy.times.length && copy.times[i]<=t)i++;
            last=t;return copy.sampleAt(t,i);
        };
    }
    private sampleAt(t:bigint,i:number) {
        if (i>=this.times.length) return this.values[this.values.length-1];
        if (i===0) return this.values[0];
        const a=this.values[i-1], b=this.values[i];
        if (this.mode==="STEP") return a;
        const span=Number(this.times[i]-this.times[i-1]);
        const u=Number(t-this.times[i-1])/span;
        if (this.mode==="LINEAR") return a+(b-a)*u;
        const h=span/1e6;
        return (2*u**3-3*u**2+1)*a+(u**3-2*u**2+u)*h*this.outgoing[i-1]+
               (3*u**2-2*u**3)*b+(u**3-u**2)*h*this.incoming[i];
    }
}
