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
        const order = forward ? this.marks : [...this.marks].reverse();
        const {loop,phase} = this.map(from);
        const offset = order.findIndex(m => forward ? m>phase : m<phase);
        const rank = (t: bigint) => {
            const p = this.map(t);
            const n = this.marks.filter(m => forward ? m<=p.phase : m<p.phase).length;
            return p.loop*BigInt(order.length)+BigInt(n);
        };
        const total = forward ? rank(to)-rank(from) : rank(from)-rank(to);
        const hits: bigint[] = [];
        for (let n=0; n<limit && BigInt(n)<total; n++) {
            const i = n+(offset<0 ? order.length : offset);
            const shift = BigInt(Math.floor(i/order.length));
            hits.push((loop+(forward ? shift : -shift))*this.duration+order[i%order.length]);
        }
        return {hits,total,merged:total>BigInt(hits.length)};
    }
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
        const i = this.times.findIndex(end => t<end);
        if (i<0) return this.values[this.values.length-1];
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
