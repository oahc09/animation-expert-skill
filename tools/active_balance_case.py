"""Real pinned MuJoCo floor/contact ablations plus procedural one-way soft patch."""
import argparse,base64,hashlib,json,math,struct,zlib
from pathlib import Path
import numpy as np
from tools.articulated_body import checked,xml
from tools.active_balance import ankle_moment,SoftPatch

def trial(tag,push,feedback,trace=False,hip=True,shots=None):
    mj=checked();s={'A':.87,'B':1.13}[tag];m=mj.MjModel.from_xml_string(xml(s,tag));d=mj.MjData(m)
    mj.mj_forward(m,d);rest=d.qpos.copy();p=m.body('pelvis').id;ch=m.body('chest').id
    feet=[m.body('foot'+side).id for side in 'LR'];sites=[m.site('sole'+side).id for side in 'LR']
    ankles=[m.jnt_dofadr[m.joint('ankle'+side).id]-6 for side in 'LR']
    hips=[m.jnt_dofadr[m.joint('hip_pitch'+side).id]-6 for side in 'LR']
    heels=[m.site('heel'+side).id for side in 'LR'];toes=[m.site('toe'+side).id for side in 'LR']
    floor=m.geom('platform').id;dt=m.opt.timestep;trace_rows=[];strong=weak=rigid_peak=root_force=pen=slip=0.;both=0;max_def=settle=0.
    patch=SoftPatch(s);loose=SoftPatch(s,False);frame_bytes=bytearray();previous=set();anchors={}
    for n in range(720):
        contacts={int(m.geom_bodyid[int(c.geom[1] if c.geom[0]==floor else c.geom[0])]) for c in d.contact if floor in c.geom}
        supported=[i for i,foot in enumerate(feet) if foot in contacts]
        both+=int(len(supported)==2)
        for i in set(supported)-previous:anchors[i]=d.site_xpos[sites[i]].copy()
        previous=set(supported)
        contact_error=max((np.linalg.norm(d.site_xpos[sites[i],:2]-anchors[i][:2]) for i in supported),default=0.)
        if n==120:d.qvel[1]+=push;plant=d.site_xpos[sites].copy()
        com=d.subtree_com[p].copy();J=np.zeros((3,m.nv));mj.mj_jacSubtreeCom(m,d,J,p);v=J@d.qvel
        moment=0
        if supported:
            anchor=np.mean([d.site_xpos[heels[i]] + (.055/.135)*(d.site_xpos[toes[i]]-d.site_xpos[heels[i]]) for i in supported],axis=0)
            moment=ankle_moment(com[1]-anchor[1],v[1],s,feedback)
        tau=175*(rest[7:]-d.qpos[7:])-11*d.qvel[6:]
        for i in supported:
            tau[ankles[i]]+=moment
            if hip:tau[hips[i]]+=moment
        sat=int(np.sum(abs(tau)>24*s**3));mask=sum(1<<i for i in supported);frame_bytes.extend(struct.pack("<BBI",mask,sat,round(contact_error*1e6)))
        d.qfrc_applied[6:]=np.clip(tau,-24*s**3,24*s**3);root_force=max(root_force,float(np.max(abs(d.qfrc_applied[:6]))))
        mj.mj_step(m,d);mj.mj_forward(m,d)
        for c in d.contact:pen=max(pen,float(-c.dist))
        if n>=120 and len(supported)==2:slip=max(slip,float(np.max(np.linalg.norm(d.site_xpos[sites,:2]-plant[:,:2],axis=1))))
        t=d.xpos[ch].copy();R=d.xmat[ch].reshape(3,3)
        kick=R@np.array([.4,.6,0.])*s if n==240 else None
        pts=patch.advance(t,R,dt,kick);bad=loose.advance(t,R,dt,kick);ref=patch.local@R.T+t
        vr=patch.signed_volume(ref)
        ve=abs(patch.signed_volume(pts)/vr-1);be=abs(patch.signed_volume(bad)/vr-1)
        delta=float(np.linalg.norm(pts[-1]-ref[-1]));strong=max(strong,ve);weak=max(weak,be)
        rigid_peak=max(rigid_peak,delta);max_def=max(max_def,delta/s)
        if n>=660:settle=max(settle,delta/s)
        if shots is not None and n in (244,719):shots.append((tag,push,feedback,hip,n,d.qpos.copy(),pts.copy(),ref.copy()))
        if trace and n%12==0:trace_rows.append({'step':n,'rootZ':round(float(d.qpos[2]),6),'floorFeet':len(supported),'comY':round(float(com[1]),6),'ankleNm':round(moment,5),'tip':np.round(pts[-1],6).tolist(),'rigidTip':np.round(ref[-1],6).tolist()})
    ratio=float(d.qpos[2]/rest[2]);return dict(build=tag,pushMS=push,feedback=feedback,hipControl=hip,status='UPRIGHT' if ratio>.86 and len(supported)==2 else 'SUPPORT_LOST',heightRatio=ratio,doubleSupportSteps=both,maxBaseForce=root_force,maxFloorPenetrationM=pen,maxDoubleSupportFootMotionM=slip,patchMaxVolumeError=strong,looseMaxVolumeError=weak,peakTipVsRigidM=rigid_peak,settledTipVsRigidPerScale=settle,trace=trace_rows,frameCount=len(frame_bytes)//6,frameSHA256=hashlib.sha256(frame_bytes).hexdigest(),frames=base64.b64encode(zlib.compress(frame_bytes)).decode())

def run(shots=None):
    rows=[trial(a,p,k,trace=(p==.2 and k==-1),shots=shots if p==.2 and k in (-1,1) else None) for a in 'AB' for p,k in [(.2,-1),(-.2,-1),(.2,0),(.2,1),(1.5,-1)]]
    rows += [trial(a,p,-1,hip=False) for a in 'AB' for p in (-.2,.2)]
    rows += [trial(a,p,-1) for a in 'AB' for p in (-.15,.15)]
    for r in rows:
        assert r['maxBaseForce']==0
        if abs(r['pushMS'])<=.2 and r['feedback']==-1 and r['hipControl']:
            assert r['status']=='UPRIGHT' and r['doubleSupportSteps']>=600 and r['maxDoubleSupportFootMotionM']<=.01, r
            assert r['peakTipVsRigidM']>.003 and r['patchMaxVolumeError']<r['looseMaxVolumeError'] and r['settledTipVsRigidPerScale']<.003, r
    assert any(r['status']=='SUPPORT_LOST' for r in rows if r['pushMS']==1.5)
    assert any(r['status']=='SUPPORT_LOST' for r in rows if r['feedback']==1)
    assert any(r['status']=='SUPPORT_LOST' for r in rows if not r['hipControl'])
    return dict(frameLayout="720 consecutive rows at 240Hz: Base64(ZLIB(little endian <BBI>)): floor-contact bit mask (left=1/right=2); saturated motors /17; largest planted foot planar distance from last contact origin (micrometres, 0 if unsupported). SHA256 of uncompressed rows.",scope='MuJoCo 3.3.7 at 240 Hz; original rigs, sagittal standing impulse, bounded joint motors only, one-way signed-volume tetra tip; not unrestricted stepping, clinical tissue or physical device',trials=rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--surfaces',type=Path);a=p.parse_args();shots=[];r=run(shots if a.surfaces else None);
    if a.surfaces:
        from tools.active_surface import render
        r['surfaceEvidence']=render(shots,a.surfaces)
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2)+'\n')
    for v in r['trials']:print(v['build'],v['pushMS'],v['feedback'],v['status'],round(v['heightRatio'],4),v['doubleSupportSteps'],round(v['patchMaxVolumeError'],5),round(v['looseMaxVolumeError'],5))
