"""Original visual locomotion, not a dynamics/balance controller. Units: seconds/metres."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image,ImageDraw

TAU=math.tau
DT=1/120

def world(surface,t,x,z):
    # Rigid translation of a slope. Hold a support point in this moving local frame.
    ramp=min(1.,max(0.,(t-2.)*1.5))
    dy=.12*math.sin(2*(t-4)) if t>4 else 0.
    dz=.18*math.sin(1.6*(t-4)) if t>4 else 0.
    return np.array([x,dy+.12*ramp*z,z+dz])

def velocity(t):
    if t<1.0:return .40
    if t<1.4:return .40+(t-1)*1.5
    if t<3:return 1.
    if t<3.24:return 1-(t-3)/.24
    if t<4.2:return 0.
    return min(.88,(t-4.2)*1.6)

def ticks_from_presentations(rate,omit=False):
    last=0
    yield 0
    for frame in range(1,rate*7+1):
        if omit and frame%11==5 and frame!=rate*7:continue
        now_us=(frame*1000000+rate-1)//rate
        tick=now_us*120//1000000
        yield from range(last+1,tick+1)
        last=tick

def simulate(legs,coupled=True,broken=False,rate=120,omit=False):
    offset=np.array([0,.5,.5,0] if legs==4 else [0,.5])*TAU
    phase=offset.copy();z=0;last_st=[False]*legs; anchors={};takeoff={};targets={};contact_ids=[0]*legs
    rows=[];events=[];duty=.60;stops={}
    for tick in ticks_from_presentations(rate,omit):
        t=tick*DT;speed=velocity(t)
        if tick==240:phase[-1]+=.64
        if tick:
            hz=(.90+speed*.75) if speed>.001 else 0.
            # Mid-stance during the authored stop; no discontinuous phase reset.
            delta=phase[None,:]-phase[:,None]-(offset[None,:]-offset[:,None])
            phase+=DT*(TAU*hz+(3.4*np.sin(delta).mean(axis=1) if coupled else 0.))
            z+=DT*speed
        feet=[];supports=[]
        for j in range(legs):
            x=(-1 if j%2==0 else 1)*(.13 if legs==2 else .19)
            hip_offset=0 if legs==2 else (-.25 if j<2 else .25)
            p=(phase[j]/TAU)%1;stance=p<duty
            local=np.array([x,z+hip_offset])
            if j not in anchors:
                anchors[j]=local.copy();takeoff[j]=local.copy();targets[j]=local.copy()
            if stance and not last_st[j]:
                contact_ids[j]+=1;events.append((tick,j,'plant'))
                # Land at the same position approached by the swing, in support coordinates.
                anchors[j]=targets[j].copy() if tick else local.copy()
            elif not stance and last_st[j]:
                events.append((tick,j,'lift'));takeoff[j]=anchors[j].copy()
                targets[j]=local+np.array([0,speed*.5/max(.90+speed*.75,.1)])
            if stance:
                loc=local if broken else anchors[j];foot=world('ground',t,*loc);lift=0.
            else:
                u=(p-duty)/(1-duty);blend=u*u*(3-2*u);lift=.105*math.sin(math.pi*u)**2
                loc=takeoff[j]*(1-blend)+targets[j]*blend;foot=world('ground',t,*loc);foot[1]+=lift
            # Finish pending swings on a stop instead of suspending a foot in mid-air.
            if 3.24<=t<4.2:
                if j not in stops:
                    prev=np.array(rows[-1]['feet'][j]);prev_t=rows[-1]['t'];origin=world('ground',prev_t,0,0)
                    uv=np.array([prev[0],prev[2]-origin[2]]);height=max(0.,prev[1]-world('ground',prev_t,*uv)[1])
                    stops[j]=(t,uv,height,last_st[j])
                since,uv,height,wasPlanted=stops[j];u=min(1.,(t-since)/.16)
                foot=world('ground',t,*uv);foot[1]+=height*(1-u*u*(3-2*u))
                stance=wasPlanted or u>=1
                if stance and not last_st[j] and not wasPlanted:
                    contact_ids[j]+=1;events.append((tick,j,'settled'))
                anchors[j]=uv.copy();takeoff[j]=uv.copy();targets[j]=uv.copy()
            feet.append(foot.tolist());supports.append(contact_ids[j] if stance else None);last_st[j]=stance
        body=world('ground',t,0,z);body[1]+=.49 if legs==2 else .43
        residual=float(np.max(np.abs(np.angle(np.exp(1j*((phase-phase[0])-(offset-offset[0])))))))
        rows.append(dict(tick=tick,t=t,z=z,speed=speed,phase=phase.copy().tolist(),residual=residual,feet=feet,support=supports,body=body.tolist()))
    return rows,events

def measure(rows):
    origins={};slip=0;min_y=0
    for r in rows:
        t=r['t'];tail=world('ground',t,0.,0.)
        for leg,(foot,plant) in enumerate(zip(r['feet'],r['support'])):
            # Independent inversion from actual world-space output, not simulation anchors.
            x,y,z=np.array(foot)-tail;plane=.12*min(1.,max(0.,(t-2)*1.5))*z
            min_y=min(min_y,y-plane)
            if plant is not None:
                uv=np.array([x,z]);key=(leg,plant);o=origins.setdefault(key,uv)
                slip=max(slip,float(np.linalg.norm(uv-o)))
    recovered=next((r['tick']-240 for r in rows[240:] if r['residual']<.02),None)
    return dict(contacts=len(origins),supportSlipMetres=slip,penetrationMetres=-min_y,phaseRecoveryTicks=recovered,
                speedAtFullStop=rows[438]['speed'],allFeetSettled=all(s is not None for s in rows[475]['support']),speedAfterRestart=rows[720]['speed'])

def features(rows,i):
    r=rows[i];f=np.array(r['feet']);old=np.array(rows[i-1]['feet'])
    body=np.array(r['body']);velocity=(f-old)/DT
    return np.r_[(f-body).ravel(),velocity.ravel(),r['speed'],*[rows[i+k]['z']-r['z'] for k in (12,24,42)]]

def indexed(examples,rows,frame):
    ids=np.array(examples);X=np.array([features(rows,i) for i in ids]);std=X.std(axis=0);std[std<1e-7]=1.
    X=(X-X.mean(axis=0))/std;scale=np.array([1+(.25 if i>=X.shape[1]-3 else 0) for i in range(X.shape[1])]);X*=scale
    queries=[];visits=0
    # Only index legal candidates; use an independent exact distance over *all* legal rows for comparison.
    labels=[tuple(x is not None for x in rows[i]['support']) for i in ids]
    blocks=[]
    for start in range(0,len(ids),16):
        for label in sorted(set(labels[start:start+16])):
            group=np.array([j for j in range(start,min(len(ids),start+16)) if labels[j]==label])
            blocks.append((label,group,X[group].min(axis=0),X[group].max(axis=0)))
    offset=np.array([.002*math.sin(k*1.9) for k in range(X.shape[1])])
    for ref in frame:
        q=X[ref]+offset
        eligible=np.array([labels[j]==labels[ref] and abs(int(ids[j]-ids[ref]))>12 for j in range(len(ids))])
        legal=np.flatnonzero(eligible)
        if not len(legal):continue
        costs=np.sum((X[legal]-q)**2,axis=1)
        exact=int(legal[np.lexsort((ids[legal],costs))[0]])
        best=(float('inf'),float('inf'))
        for tag,group,lo,hi in blocks:
            if tag!=labels[ref]:continue
            group=group[eligible[group]]
            if not len(group):continue
            bound=float(np.sum((np.maximum(0,lo-q)+np.minimum(0,hi-q))**2))
            if bound>best[0]+1e-11:continue
            for j in group:
                c=float(np.sum((X[j]-q)**2));best=min(best,(c,int(ids[j])));visits+=1
        if best[1]!=int(ids[exact]):raise AssertionError((best,ids[exact]))
        queries.append(dict(queryTick=int(ids[ref]),selectedTick=best[1],cost=best[0]))
    if not queries:raise AssertionError('no eligible motion queries')
    return dict(count=len(queries),exactIndexedAgreement=len(queries),evaluatedPairs=visits,queries=queries)

def continuity():
    # Position and velocity of a reference root channel; each interruption captures the visible state.
    w=12.;tc=.27;schedule=[(0,.4),(.45,1.),(1.05,0.),(1.16,.85)]
    a=v=target=0.;switch=0.;diag=[]
    def sample(t):
        d=t-switch;dx=a-target;b=v+w*dx;e=math.exp(-w*d)
        return (target+(dx+b*d)*e,(v-w*b*d)*e)
    for t,new in schedule:
        old,oldv=sample(t);a,v,target,switch=old,oldv,new,t
        now,nv=sample(t)
        # Linear crossfade from current pose over the same fixed window has a velocity step.
        diag.append(dict(at=t,positionJump=abs(now-old),velocityJump=abs(nv-oldv),linearVelocityJump=abs((new-old)/tc-oldv)))
    if max(x['velocityJump'] for x in diag)>1e-12:raise AssertionError(diag)
    return diag

def overview(rows,biped,out):
    im=Image.new('RGB',(800,300),'#101e30');d=ImageDraw.Draw(im)
    for c,(tick,label) in enumerate([(170,'RUN'),(382,'BRAKE'),(475,'REST'),(690,'RESTART')]):
        for rowset,cy,color in [(rows,95,'#6ee1c3'),(biped,223,'#f4b677')]:
            r=rowset[tick];body=np.array(r['body']);bx=200*c+100
            def proj(p):
                x,y,z=np.array(p)-body;return (bx+int(115*z+52*x),cy-int(105*y-13*x))
            a=proj(body+np.array([0,0,-.24 if len(r['feet'])==4 else -.065]));b=proj(body+np.array([0,0,.24 if len(r['feet'])==4 else .065]))
            d.line([a,b],fill=color,width=12)
            for j,foot in enumerate(r['feet']):
                hip=body+np.array([(-1 if j%2==0 else 1)*.12,0,(.18 if j>=2 else -.18) if len(r['feet'])==4 else 0])
                end=np.array(foot);mid=(hip+end)/2+np.array([0,.02,.10 if j<2 else -.09])
                d.line([proj(hip),proj(mid),proj(end)],fill=color,width=3);x,y=proj(end)
                d.ellipse((x-4,y-4,x+4,y+4),fill='#e8f7a1' if r['support'][j] is not None else '#7699b0')
        d.text((200*c+14,12),label,fill='#dceaea')
    im.save(out/'gaits.png')

def run(out):
    out.mkdir(parents=True,exist_ok=True);b,be=simulate(2);q,qe=simulate(4);control,_=simulate(4,False);bad,_=simulate(4,True,True)
    repeat,re=simulate(4);assert q==repeat and qe==re
    m={k:measure(s) for k,s in [('biped',b),('quadruped',q),('uncoupledControl',control),('unlockControl',bad)]}
    for k in ['biped','quadruped']:
        assert m[k]['supportSlipMetres']<1e-10 and m[k]['penetrationMetres']<1e-10 and m[k]['phaseRecoveryTicks'] is not None and m[k]['allFeetSettled']
    assert m['uncoupledControl']['phaseRecoveryTicks'] is None and m['unlockControl']['supportSlipMetres']>.03
    # Simulated display omissions must not change simulation ticks/events when sampling common frames.
    for rate in [30,60,120]:
        skipped,seq=simulate(4,rate=rate,omit=True)
        assert q==skipped and seq==qe
    result=dict(models='biped/quadruped procedural; visual contact, not balanced physics',layers=m,
        search=indexed(range(20,len(b)-45,2),b,range(2,348,9)),interruptions=continuity(),perturbTick=240,
        eventSHA256=hashlib.sha256(repr(qe).encode()).hexdigest())
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    with (out/'phase.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['tick','phase0','phase1','phase2','phase3','phase_error','uncoupled_error','speed'])
        for r,s in zip(q,control):w.writerow([r['tick'],*[round(x,7) for x in r['phase']],round(r['residual'],7),round(s['residual'],7),round(r['speed'],7)])
    overview(q,b,out)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);run(p.parse_args().out)
