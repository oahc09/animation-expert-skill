/** Feature-only, replayable host reference. No audio capture or raw sample retention. */
const clip=(x:number,a:number,b:number)=>Math.max(a,Math.min(b,x));
export type Spectrum={rms:number,peakBin:number,binHz:number,highRatio:number,flux:number,center:number,envelope:number};
export class AudioFeatures {
  private prev?:Float64Array; private last?:number; private env=0;
  reset(){this.prev=undefined;this.last=undefined;this.env=0;}
  analyze(samples:Float32Array,rate:number,end:number):Spectrum {
    const n=samples.length;
    if(n<4||n>4096||((n&(n-1))!==0)||!Number.isFinite(rate)||rate<=0||!Number.isFinite(end)||samples.some(x=>!Number.isFinite(x)))throw new RangeError('invalid window');
    if(this.last!==undefined&&end<=this.last)throw new RangeError('audio clock must increase');
    const elapsed=this.last===undefined?n/rate:end-this.last;
    if(elapsed>.5)this.reset();
    const dt=this.last===undefined?n/rate:elapsed;
    const re=new Float64Array(n),im=new Float64Array(n);let energy=0;
    for(let i=0,j=0;i<n;i++){
      re[j]=samples[i]*(.5-.5*Math.cos(2*Math.PI*i/n)); energy+=samples[i]**2;
      let bit=n>>1;while(bit>0&&(j&bit)){j^=bit;bit>>=1;}j^=bit;
    }
    for(let m=2;m<=n;m*=2){
      for(let j=0;j<m/2;j++){
        const a=-2*Math.PI*j/m,c=Math.cos(a),s=Math.sin(a);
        for(let i=j;i<n;i+=m){const k=i+m/2,x=re[k]*c-im[k]*s,y=re[k]*s+im[k]*c;
          re[k]=re[i]-x;im[k]=im[i]-y;re[i]+=x;im[i]+=y;}
      }
    }
    const mag=new Float64Array(n/2+1);let peakBin=0,all=0,high=0,flux=0;
    const prev=this.prev?.length===mag.length?this.prev:undefined;
    for(let i=0;i<mag.length;i++){
      mag[i]=Math.hypot(re[i],im[i])*2/n;
      if(mag[i]>mag[peakBin])peakBin=i;
      all+=mag[i]**2;if(i*rate/n>=1200)high+=mag[i]**2;
      if(prev){const ref=Math.max(prev[i],prev[Math.max(0,i-1)],prev[Math.min(mag.length-1,i+1)]);
        flux+=Math.max(0,mag[i]-ref);}
    }
    const rms=Math.sqrt(energy/n);
    this.env+=(1-Math.exp(-dt/(rms > this.env ? .035 : .16)))*(rms-this.env);
    this.prev=mag;this.last=end;
    return {rms,peakBin,binHz:rate/n,highRatio:all>1e-15?high/all:0,flux:flux/mag.length,center:end-n/(2*rate),envelope:this.env};
  }
}
export type SignalEvent={kind:'beat'|'blow'|'touch',seconds:number,confidence:number};
export class SignalBus {
  private live=true;private microphone=false;private last=-Infinity;private start=NaN;
  private armed=true;private beatAt=-Infinity;private floor=.008;private listeners=new Set<(e:SignalEvent)=>void>();
  subscribe(fn:(e:SignalEvent)=>void){if(!this.live)throw Error('disposed');this.listeners.add(fn);return ()=>this.listeners.delete(fn);}
  permission(granted:boolean){this.microphone=granted;this.start=NaN;this.armed=true;this.beatAt=-Infinity;this.floor=.008;}
  dispose(){this.live=false;this.microphone=false;this.listeners.clear();}
  private emit(kind:SignalEvent['kind'],seconds:number,confidence:number){const e={kind,seconds,confidence};for(const fn of this.listeners)fn(e);return e;}
  touch(t:number){if(!this.live||!Number.isFinite(t)||t<=this.last)return;this.last=t;return this.emit('touch',t,1);}
  audio(s:Spectrum){
    if(!this.live||!this.microphone||!Object.values(s).every(Number.isFinite)||s.center<=this.last)return;
    if(s.center-this.last>.3){this.start=NaN;this.armed=true;}
    this.last=s.center;
    const strong=s.rms>Math.max(.035,2.6*this.floor)&&s.highRatio>.46;
    if(strong){
      if(!Number.isFinite(this.start))this.start=s.center;
      if(this.armed&&s.center-this.start>=.12){this.armed=false;return this.emit('blow',s.center,clip(s.highRatio,0,1));}
    }else{
      this.start=NaN;
      if(s.rms<Math.max(.025,1.6*this.floor)){this.armed=true;this.floor=.96*this.floor+.04*s.rms;}
      if(s.flux>.003&&s.center-this.beatAt>.16){this.beatAt=s.center;return this.emit('beat',s.center,clip(s.flux*30,0,1));}
    }
  }
}
type V3=readonly [number,number,number];
export class InertialPose {
  private q:[number,number,number,number]=[1,0,0,0];private t?:number;
  reset(){this.q=[1,0,0,0];this.t=undefined;}
  sample(t:number,gyro:V3,accel:V3){
    if(!Number.isFinite(t)||![...gyro,...accel].every(Number.isFinite)||this.t!==undefined&&t<=this.t)throw RangeError('invalid imu input');
    if(this.t===undefined||t-this.t>.25){this.q=[1,0,0,0];this.t=t;return {q:[...this.q],available:false};}
    const dt=t-this.t;this.t=t;
    const [w,x,y,z]=this.q,weight=Math.hypot(...accel);
    let [gx,gy,gz]=gyro;
    if(weight>.8&&weight<1.2){
      const [ax,ay,az]=accel.map(a=>a/weight),ex=2*(x*z-w*y),ey=2*(y*z+w*x),ez=1-2*(x*x+y*y);
      gx+=(ay*ez-az*ey)*1.4;gy+=(az*ex-ax*ez)*1.4;gz+=(ax*ey-ay*ex)*1.4;
    }
    const k=.5*dt;const a=w+k*(-x*gx-y*gy-z*gz),b=x+k*(w*gx+y*gz-z*gy),
      c=y+k*(w*gy+z*gx-x*gz),d=z+k*(w*gz+x*gy-y*gx),norm=Math.hypot(a,b,c,d);
    this.q=[a/norm,b/norm,c/norm,d/norm];return {q:[...this.q],available:true};
  }
}
