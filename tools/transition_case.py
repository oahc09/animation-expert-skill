"""Source-first locomotion transitions on a pinned 74-node local TRS rig (not mocap)."""
import argparse,json,math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
from tools import robot_motion as robot
from tools.inertial_pose import Transition,delta

FPS=120;DT=1/FPS;H=1e-5
NAMES=('Idle','Walking','Running','Standing','WalkJump')
SPEED=dict(Idle=0.,Walking=1.1,Running=2.9,Standing=0.,WalkJump=.85)
FEET=[3,67];PELVIS=8


class Clips:
    def __init__(self,asset):
        self.g,self.acc=robot.load(asset)
        self.clips={k:v for k,v in robot.sequences(self.g,self.acc,FPS).items() if k in NAMES}
        labels=[];features=[];self.keys=[]
        for key,(times,pose) in self.clips.items():
            # Orthogonal actor frame: CC0 motions are in place. Trajectory and 1.75 m canonical
            # standing height are application annotations, not measured physical units or mocap.
            if key=='Idle':
                self.scale=1.75/np.ptp(robot.positions(self.g,pose)[:,:,1])
        for key,(times,pose) in self.clips.items():
            m=robot.matrices(self.g,pose);w=m[:,:,:3,3]*self.scale
            root=np.zeros((len(times),3));root[:,2]=SPEED[key]*times
            world=w+root[:,None,:]
            for i in range(2,len(times)-int(.21*FPS)-1,2): # leave a future margin, never select a clip tail.
                f=np.r_[(w[i,FEET]-w[i,PELVIS]).ravel(),((world[i,FEET]-world[i-1,FEET])*FPS).ravel(),
                        (world[i,PELVIS]-world[i-1,PELVIS])*FPS,*np.concatenate([root[i+d]-root[i] for d in (6,12,24)])]
                features.append(f);labels.append(tuple(w[i,FEET,1]/self.scale<.2));self.keys.append((key,i))
        self.raw=np.array(features);self.tags=np.array(labels);self.mean=self.raw.mean(0);self.dev=np.maximum(self.raw.std(0),.01)
        self.weights=np.r_[[1.]*6,[.55]*6,[.7]*3,[1.5]*9];self.X=(self.raw-self.mean)/self.dev*np.sqrt(self.weights)
        self.blocks=[np.arange(i,min(i+12,len(self.X))) for i in range(0,len(self.X),12)]
        self.box=[(self.X[z].min(0),self.X[z].max(0)) for z in self.blocks]
    def pose(self,name,t):
        times,(p,q,s)=self.clips[name];x=np.clip(t*FPS,0,len(times)-1);i=min(math.floor(x),len(times)-2);u=x-i
        a,b=R.from_quat(q[i]),R.from_quat(q[i+1]);return ((1-u)*p[i]+u*p[i+1],(R.from_rotvec(u*(b*a.inv()).as_rotvec())*a).as_quat(),(1-u)*s[i]+u*s[i+1])
    def query(self,q,contacts,allow,previous):
        q=(q-self.mean)/self.dev*np.sqrt(self.weights)
        valid=np.array([c in allow and not(c==previous[0] and abs(f-previous[1])<12) for c,f in self.keys])
        valid &= (self.tags[:,contacts].all(1) if len(contacts) else True)
        idx=np.flatnonzero(valid)
        if not len(idx):raise ValueError(('no legal continuation',contacts,allow,previous))
        penalty=np.array([.35 if k[0]!=previous[0] else 0 for k in self.keys])
        cost=lambda js:((self.X[js]-q)**2).sum(1)+penalty[js]
        exact=min(zip(cost(idx),idx));best=(float('inf'),-1);pairs=0
        for block,(lo,hi) in zip(self.blocks,self.box):
            b=block[valid[block]]
            if not len(b) or ((np.maximum(0,lo-q)+np.minimum(0,hi-q))**2).sum()+penalty[b].min()>best[0]+1e-10:continue
            pairs+=len(b);best=min(best,min(zip(cost(b),b)))
        if best!=exact:raise AssertionError('bounded candidate disagrees with exhaustive legal search')
        return int(best[1]),len(idx),pairs


def mix(a,b,u):
    u=np.clip(u,0,1);ra,rb=R.from_quat(a[1]),R.from_quat(b[1])
    return ((1-u)*a[0]+u*b[0],(R.from_rotvec(u*(rb*ra.inv()).as_rotvec())*ra).as_quat(),(1-u)*a[2]+u*b[2])

def magnitude(x):return float(np.max(np.linalg.norm(x,axis=1)))

def run(asset,out):
    db=Clips(asset);g=db.g;switch=[(.40,'Walking',[0]),(.62,'Running',[0]),(.94,'Standing',[]),(1.03,'Running',[1])]
    # Both modes receive exactly the same search results and live underlying clip poses.
    fn={k:lambda t:db.pose('Idle',.2+t) for k in ['inertial','crossfade']};prev=('Idle',24);rec=[];segments=[]
    for at,kind,locks in switch:
        oldfn=fn.copy();before=oldfn['inertial'](at);earlier=oldfn['inertial'](at-DT)
        w=robot.positions(g,tuple(np.array([x,y]) for x,y in zip(earlier,before)))*db.scale
        q=np.r_[(w[1,FEET]-w[1,PELVIS]).ravel(),((w[1,FEET]-w[0,FEET])*FPS+[0,0,SPEED[prev[0]]]).ravel(),(w[1,PELVIS]-w[0,PELVIS])*FPS+[0,0,SPEED[prev[0]]],*np.concatenate([[0,0,SPEED[kind]*d/FPS] for d in (6,12,24)])]
        j,legal,visited=db.query(q,locks,{kind},prev);key,frame=db.keys[j];origin=frame/FPS
        target=lambda t,k=key,o=origin,at=at:db.pose(k,o+t-at)
        tgt=target(at);tv=delta(tgt,target(at+H),H);results={}
        for mode in fn:
            prevfn=oldfn[mode];old=prevfn(at);left=delta(prevfn(at-H),old,H);trans=Transition(old,left,tgt,tv,settle=.28)
            if mode=='inertial':fn[mode]=lambda t,trans=trans,target=target,at=at:trans.evaluate(t-at,target(t))
            else:fn[mode]=lambda t,prevfn=prevfn,target=target,at=at:mix(prevfn(t),target(t),(t-at)/.28)
            cur=fn[mode](at);right=delta(cur,fn[mode](at+H),H)
            prev_speed=delta(prevfn(at-2*H),prevfn(at-H),H);next_speed=delta(fn[mode](at+H),fn[mode](at+2*H),H)
            jump=delta(old,cur,1)
            results[mode]=dict(localPositionJumpSceneUnits=magnitude(jump[0]),angleJumpRad=magnitude(jump[1]),linearVelocityJump=magnitude(right[0]-left[0]),angularVelocityJump=magnitude(right[1]-left[1]),
                  angularAccelerationBefore=magnitude((left[1]-prev_speed[1])/H),angularAccelerationAfter=magnitude((next_speed[1]-right[1])/H))
        rec.append(dict(at=at,clip=key,frame=frame,requiresFeet=locks,eligible=legal,evaluated=visited,mode=results))
        segments.append((at,fn.copy(),key,origin));prev=(key,frame)
    # Independent actual FK of rendered foot controls. The locked controls are not children
    # of leg tips in this artist rig; the visible skinned ankle discrepancy is NOT a contact metric.
    anchors={};worst=unlocked=0.;count=0;total=0;intervals=0;travel=0.;crossing=0;views=[]
    for k,(at,funcs,key,origin) in enumerate(segments):
        old_contacts=set(anchors);tend=segments[k+1][0] if k+1<len(segments) else at+.36
        for serial,t in enumerate(np.arange(at,tend-1e-7,DT)):
            raw=funcs['inertial'](t);local=[a.copy() for a in raw];expand=lambda p:tuple(x[None] for x in p)
            mat=robot.matrices(g,expand(raw))[0]
            src=robot.positions(g,expand(db.pose(key,origin+t-at)))[0]
            # World locomotion track used during lock; pose source itself remains in place.
            stride=np.array([0.,0.,travel+(t-at)*SPEED[key]])/db.scale
            for leg in FEET:
                if src[leg,1]>=.2:anchors.pop(leg,None);continue
                cur=mat[leg,:3,3]+stride
                if serial==0 and leg in old_contacts:crossing+=1
                if leg not in anchors:anchors[leg]=cur.copy();intervals+=1
                ref=anchors[leg];local[0][leg]=(np.linalg.inv(mat[2])@np.r_[ref-stride,1])[:3]
                unlocked=max(unlocked,float(np.linalg.norm(cur-ref)*db.scale));count+=1
            outw=robot.positions(g,expand(local))[0]
            for leg,ref in anchors.items():worst=max(worst,float(np.linalg.norm(outw[leg]+stride-ref)*db.scale))
            if serial in (4,9):
                # Compare unconstrained full pose for both methods, identical camera/lighting.
                views.append((round(t,3),key,{name:robot.matrices(g,expand(fn_(t)))[0] for name,fn_ in funcs.items()}))
            total+=1
        travel+=(tend-at)*SPEED[key]
    assert all(v['mode']['inertial']['angularVelocityJump']<.04 and v['mode']['inertial']['angleJumpRad']<1e-7 for v in rec)
    assert worst<=.01 and unlocked>.01 and count>10 and crossing>0
    result=dict(license='CC0 RobotExpressive; artist-authored not mocap',assetSha256=robot.SHA,numberOfNodes=len(g['nodes']),databaseRows=len(db.X),featureLanes=db.X.shape[1],applicationSceneUnitsToMetres=db.scale,
        transitions=rec,emittedFullPoses=total,contactSamples=count,contactIntervals=intervals,locksSpanningSwitch=crossing,maxPlantedControlSlipM=worst,withoutLockSlipM=unlocked,
        boundary='local TRS continuity before IK; spatial angular velocity in parent frame; no angular acceleration continuity claim; clip end clamps; 95% spring duration vs exact finite crossfade. Canonical metre scale and path are explicit application annotations. Lock is on independent skin-bound foot controllers, not the lower-leg endpoints.')
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    from PIL import Image,ImageDraw
    from tools.robot_raster import RobotRaster
    rr=RobotRaster(Path(asset),142,146); names=['crossfade','inertial'];ims=Image.new('RGB',(142*len(views),2*171),(22,40,52));draw=ImageDraw.Draw(ims)
    for method in names:rr.mm[method]=np.array([v[2][method] for v in views])
    bounds=np.array([rr.frame(method,i,boundsOnly=True) for method in names for i in range(len(views))])
    x,y=bounds[:,:2].min(0);X,Y=bounds[:,2:].max(0);scale=min(125/(X-x),129/(Y-y));camera=(scale,71-scale*(x+X)/2,73-scale*(y+Y)/2)
    for row,method in enumerate(names):
        for i,(at,key,_) in enumerate(views):
            rgb,face=rr.frame(method,i,camera=camera);assert (face>=0).any() and not (face[[0,-1],:]>=0).any() and not(face[:,[0,-1]]>=0).any()
            ims.paste(Image.fromarray(rgb),(142*i,171*row));draw.text((142*i+3,171*row+145),f'{method} {at:.3f}s',fill='white');draw.text((142*i+3,171*row+157),key,fill='#99becd')
    ims.save(out/'compared.webp',lossless=True)
    (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asset',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    print(json.dumps(run(a.asset,a.out),indent=2))
