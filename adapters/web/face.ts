/** Original host adapter. All left/right names belong to the character, not the viewer. */
const names = ['blinkLeft','blinkRight','wideLeft','wideRight','smile','surprise','jaw','viseme','gazeX','gazeY'] as const;
export type AU = typeof names[number];
export type Scores = Partial<Record<AU,number>>;
export type FaceFrame = { actor:string; seconds:number; scores:Scores; inputMirrored?:boolean; previewMirrored?:boolean };
export interface FaceProfile {
  calibration?:Partial<Record<AU,readonly [number,number]>>;
  viseme:boolean;
  minCutoff:number; beta:number;
}
const unit=(x:number)=>Math.max(0,Math.min(1,x));
const signed=(x:number)=>Math.max(-1,Math.min(1,x));
const side: Partial<Record<AU,AU>>={blinkLeft:'blinkRight',blinkRight:'blinkLeft',wideLeft:'wideRight',wideRight:'wideLeft'};
const alpha=(hz:number,dt:number)=>1/(1+1/(2*Math.PI*hz*dt));
const blank=():Record<AU,number>=>({blinkLeft:0,blinkRight:0,wideLeft:0,wideRight:0,smile:0,surprise:0,jaw:0,viseme:0,gazeX:0,gazeY:0});
type History={t:number,raw:Record<AU,number>,value:Record<AU,number>,velocity:Record<AU,number>};
export class FaceMixer {
  private history=new Map<string,History>();
  constructor(private readonly profile:FaceProfile){
    if(!Number.isFinite(profile.minCutoff)||profile.minCutoff<=0||!Number.isFinite(profile.beta)||profile.beta<0)throw new RangeError('invalid cutoff');
  }
  reset(actor:string){this.history.delete(actor);}
  sample(frame:FaceFrame) {
    const {actor,seconds:t,scores}=frame;
    if(!actor||!Number.isFinite(t))throw new RangeError('missing actor or timestamp');
    const h=this.history.get(actor),dt=h?t-h.t:0;
    if(h&&dt<=0)throw new RangeError('actor clock must increase');
    const fresh=!h||dt>.5;
    const raw=blank(),v=blank(),vel=blank(),missing:AU[]=[],invalid:AU[]=[];
    for(const ch of names){
      const key=(frame.inputMirrored&&side[ch])||ch;
      let value=scores[key];
      if(value===undefined){missing.push(ch);value=0;}
      else if(!Number.isFinite(value)){invalid.push(ch);value=0;}
      else if(ch==='gazeX'||ch==='gazeY')value=signed(value*(ch==='gazeX'&&frame.inputMirrored?-1:1));
      else {
        const [base,peak]=this.profile.calibration?.[ch]||[0,1];
        if(!Number.isFinite(base)||!Number.isFinite(peak)||peak-base<1e-6){invalid.push(ch);value=0;}
        else value=unit((value-base)/(peak-base));
      }
      raw[ch]=value;
      if(fresh||invalid.includes(ch)){v[ch]=value;continue;}
      const dAlpha=alpha(1,dt);
      vel[ch]=h!.velocity[ch]+dAlpha*((value-h!.raw[ch])/dt-h!.velocity[ch]);
      v[ch]=h!.value[ch]+alpha(this.profile.minCutoff+this.profile.beta*Math.abs(vel[ch]),dt)*(value-h!.value[ch]);
    }
    this.history.set(actor,{t,raw,value:v,velocity:vel});
    const jaw=unit(Math.max(v.jaw,this.profile.viseme?0:v.viseme,.65*v.surprise));
    const aperture=(which:'Left'|'Right')=>unit((1-v[`blink${which}`])*(.72+.28*Math.max(v[`wide${which}`],v.surprise)));
    const lx=aperture('Left'),rx=aperture('Right');
    const gl=signed(v.gazeX)*lx,gr=signed(v.gazeX)*rx;
    return {actor,t,missing,invalid,previewMirror:!!frame.previewMirrored,
      rig2d:{eyeOpenL:lx,eyeOpenR:rx,pupilXL:gl,pupilXR:gr,pupilYL:v.gazeY*lx,pupilYR:v.gazeY*rx,
        brow:unit(v.surprise*.8+.12*v.smile),mouthOpen:jaw,mouthWide:v.smile,lipShape:this.profile.viseme?v.viseme:0},
      morph3d:{blinkL:v.blinkLeft,blinkR:v.blinkRight,wideL:(1-v.blinkLeft)*Math.max(v.wideLeft,v.surprise),
        wideR:(1-v.blinkRight)*Math.max(v.wideRight,v.surprise),jawOpen:jaw,lipRound:this.profile.viseme?v.viseme:0,
        smile:v.smile,gazeX:v.gazeX,gazeY:v.gazeY}};
  }
}
