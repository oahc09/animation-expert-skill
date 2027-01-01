"""Host-only finite rigid-body fall, contact and physics→animation reconstruction on two original rigs."""
import argparse,csv,json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.articulated_body import checked,xml,ik,handoff,recovery
def run(out,foot_policy='support',contact_time=.009,render=False):
 out=Path(out);out.mkdir(parents=True,exist_ok=True);mj=checked();report=[];allrows=[];shots=[];surfaces=[];renderers=[];silhouettes=[]
 for tag,scale in [('A',.87),('B',1.13)]:
  m=mj.MjModel.from_xml_string(xml(scale,tag,contact_time));d=mj.MjData(m);mj.mj_forward(m,d);rest=d.qpos.copy();site=lambda k:d.site_xpos[m.site(k).id].copy()
  targets={k:site(k) for k in ('soleL','soleR','heelL','toeL','heelR','toeR','handR','sternum')};soles=[];hand=[];right=[];frames=[];angles=[]
  # Three simultaneous adaptively weighted end constraints, including unreachable hand goal.
  for i in range(61):
   h=i/60;smooth=lambda u:u*u*(3-2*u);reach=smooth(min(1,h*2)) if h<.5 else smooth(max(0,(1-h)*2))
   lift=math.sin(math.pi*min(1,h*2))**2;left=targets['soleL'];R=targets['soleR']+scale*np.array([0,.13*min(1,h*2),.09*lift])
   goal=targets['handR']+scale*np.array([.08*reach,.85*reach,.40*reach])
   tg={'soleL':(left,60.),'soleR':(R,60.),'handR':(goal,1.),'sternum':(targets['sternum'],.55)}
   for side,offset in [('L',np.zeros(3)),('R',R-targets['soleR'])]:
    for endpoint in (('toe','heel') if foot_policy=='support' else ()):
     name=endpoint+side;tg[name]=(targets[name]+offset,30.)
   e=ik(m,d,tg,rest);soles.append(e['soleL']);right.append(e['soleR']);hand.append(e['handR']);frames.append(d.qpos.copy());angles.append(d.site_xpos.copy());allrows.append([tag,'ik',i,max(e['soleL'],e['soleR']),e['handR'],0,0,d.qpos[2]])
  assert max(soles+right)<.01 and max(hand)>.03,(soles,right,hand)
  # ID-stable transfer. Run a simulated side step after support loss; no external model or contact script.
  q,v=handoff(m,frames[-2],frames[-1],1/60);d.qpos[:]=q;d.qvel[:]=v;d.qvel[0]+=.75;d.qvel[4]+=.85;mj.mj_forward(m,d)
  visible=[('Reach',frames[30])];first=float(np.linalg.norm(d.qpos-frames[-1]));startZ=float(d.qpos[2]);contacts=0;saturated=0;maxStep=0.;minZ=startZ;last=d.xpos.copy();imgs=[('IK reach',angles[30],'sites')]
  sav=None;trueReplay=None;maxPen=0.;worstContact=None;dt=m.opt.timestep
  for i in range(480):
   # Motors go soft during transfer, then use bounded stabilisation. The engine solves contacts, inertia and joints.
   gain=0. if i<150 else 7.;target=frames[-1][7:];err=target-d.qpos[7:]
   raw=gain*err-.5*d.qvel[6:];force=np.clip(raw,-3.,3.);saturated+=int(np.count_nonzero(abs(raw)>3.));d.qfrc_applied[:]=0;d.qfrc_applied[6:]=force
   mj.mj_step(m,d);mj.mj_forward(m,d);contacts+=int(d.ncon>0)
   for contact in d.contact:
    if -contact.dist>maxPen:
     maxPen=float(-contact.dist);worstContact=dict(step=i,bodies=[m.body(int(m.geom_bodyid[k])).name for k in contact.geom],distance=float(contact.dist))
   minZ=min(minZ,d.qpos[2]);jump=float(np.linalg.norm(d.xpos-last,axis=1).max());maxStep=max(maxStep,jump);last=d.xpos.copy()
   assert np.isfinite(d.qpos).all() and np.isfinite(d.qvel).all()
   allrows.append([tag,'dynamics',i,0,0,float(np.linalg.norm(force)),d.ncon,float(d.qpos[2])])
   if i in (0,120,250,479):imgs.append(('Physics '+str(i),d.xpos.copy(),'bodies'));visible.append(('Physics '+str(i),d.qpos.copy()))
   if i==239:
    state=mj.mjtState.mjSTATE_INTEGRATION;sav=np.empty(mj.mj_stateSize(m,state));mj.mj_getState(m,d,sav,state)
   if i==279:trueReplay=d.qpos.copy()
  end=d.qpos.copy();endV=d.qvel.copy();endFoot=site('soleL');target=frames[-1].copy();target[:2]=end[:2]
  # Same-world anchor and cubic handover: never reset the animated root to author origin.
  recover=[];last=None;maxRecover=0
  for i in range(121):
   d.qpos[:]=recovery(m,end,target,i/120,endV);mj.mj_forward(m,d);recover.append(d.qpos.copy())
   if last is not None:maxRecover=max(maxRecover,float(np.linalg.norm(d.xpos-last,axis=1).max()))
   last=d.xpos.copy()
   if i in (30,80,120):imgs.append(('Return '+str(i),d.xpos.copy(),'bodies'));visible.append(('Return '+str(i),d.qpos.copy()))
  d2=mj.MjData(m);mj.mj_setState(m,d2,sav,mj.mjtState.mjSTATE_INTEGRATION);mj.mj_forward(m,d2)
  for i in range(240,280):
   raw=7*(frames[-1][7:]-d2.qpos[7:])-.5*d2.qvel[6:];d2.qfrc_applied[:]=0;d2.qfrc_applied[6:]=np.clip(raw,-3.,3.);mj.mj_step(m,d2);mj.mj_forward(m,d2)
  replay=float(np.max(abs(trueReplay-d2.qpos)));startRecovery=float(np.max(abs(recover[0]-end)));endError=float(np.linalg.norm(recover[-1][:3]-target[:3]))
  assert first==0 and startRecovery<1e-12 and endError<1e-8 and replay<1e-10 and contacts>200 and minZ<.70*startZ and maxStep<.10 and maxRecover<.06,(first,startRecovery,replay,contacts,minZ,startZ,maxStep,maxRecover)
  if foot_policy=='support' and contact_time==.009:assert maxPen<.012,(tag,worstContact)
  report.append(dict(build=tag,scale=scale,bodies=m.nbody-1,hinges=m.njnt-1,ikFrames=len(frames),footResidualMetres=max(soles+right),maxUnreachableHandResidualMetres=max(hand),startHeightMetres=startZ,minHeightMetres=float(minZ),contactSteps=contacts,maxContactPenetrationMetres=float(maxPen),worstContact=worstContact,saturationRatio=saturated/(480*(m.nv-6)),firstTransitionPoseError=first,recoveryStartError=startRecovery,recoveryTargetRootError=endError,replay40StepMaxAbs=replay,physicsMaxJointStepMetres=maxStep,recoveryMaxJointStepMetres=maxRecover))
  sheet=Image.new('RGB',(4*215,2*180),'#172e31');draw=ImageDraw.Draw(sheet)
  for c,(label,points,kind) in enumerate(imgs[:8]):
   x0=(c%4)*215;y0=(c//4)*180
   def project(pos):x,y,z=pos;return x0+82+(x*.65+y*.50)*104/scale,y0+143-z*94/scale
   draw.line((x0+3,y0+143,x0+211,y0+143),fill='#607c71');draw.text((x0+5,y0+5),tag+' / '+label,fill='#cde4cc')
   if kind=='sites':
    for pos in points:
     x,y=project(pos);draw.ellipse((x-3,y-3,x+3,y+3),fill='#e7bc89')
   else:
    for j in range(1,m.nbody):
     parent=m.body_parentid[j];a=project(points[j]);b=project(points[parent]);
     if parent:draw.line([a,b],fill='#81ceb6',width=4)
     draw.ellipse((a[0]-3,a[1]-3,a[0]+3,a[1]+3),fill='#ebbd8d')
  shots.append(sheet)
  if render:
   from OpenGL import GL
   sheet=Image.new('RGB',(4*260,2*200),'#152423');draw=ImageDraw.Draw(sheet)
   cam=mj.MjvCamera();mj.mjv_defaultCamera(cam);cam.distance=2.3*scale;cam.azimuth=123;cam.elevation=-13
   cloud=[]
   for _,q in visible:
    d.qpos[:]=q;mj.mj_forward(m,d)
    for gid in range(1,m.ngeom):cloud.extend([d.geom_xpos[gid]-m.geom_rbound[gid],d.geom_xpos[gid]+m.geom_rbound[gid]])
   cloud=np.asarray(cloud);center=(cloud.max(0)+cloud.min(0))/2;radius=np.max(np.linalg.norm(cloud-center,axis=1));cam.lookat[:]=center;cam.distance=radius*1.13/math.sin(math.radians(m.vis.global_.fovy)/2)

   with mj.Renderer(m,height=180,width=260) as renderer:
    renderer.update_scene(d,camera=cam);ctx=GL.glGetString(GL.GL_RENDERER);renderers.append(ctx.decode() if isinstance(ctx,bytes) else str(ctx))
    for j,(label,q) in enumerate(visible):
     d.qpos[:]=q;mj.mj_forward(m,d);renderer.update_scene(d,camera=cam);pic=renderer.render().copy();assert pic.std()>10
     renderer.enable_segmentation_rendering();renderer.update_scene(d,camera=cam);seg=renderer.render().copy();renderer.disable_segmentation_rendering()
     yy,xx=np.nonzero((seg[:,:,1]==mj.mjtObj.mjOBJ_GEOM)&(seg[:,:,0]>0));assert len(xx)>130 and min(xx.min(),yy.min(),259-xx.max(),179-yy.max())>=4,(tag,label,len(xx),xx.min(),xx.max(),yy.min(),yy.max())
     silhouettes.append(dict(build=tag,take=label,pixels=len(xx),bounds=[int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max())]))

     sheet.paste(Image.fromarray(pic),((j%4)*260,(j//4)*200+20));draw.text(((j%4)*260+5,(j//4)*200+3),tag+' / '+label,fill='#dae9cd')
   surfaces.append(sheet)

 both=Image.new('RGB',(860,720));both.paste(shots[0],(0,0));both.paste(shots[1],(0,360));both.save(out/'poses.webp',lossless=True)
 if render:
  board=Image.new('RGB',(1040,800));board.paste(surfaces[0],(0,0));board.paste(surfaces[1],(0,400));board.save(out/'surfaces.webp',lossless=True)
 with (out/'solver.csv').open('w',newline='') as f:
  c=csv.writer(f,lineterminator='\n');c.writerow(['build','phase','step','footErrorM','rightHandErrorM','motorTorqueL2','contacts','rootZ']);c.writerows(allrows)
 (out/'report.json').write_text(json.dumps(dict(mujoco=mj.__version__,footPolicy=foot_policy,contactTimeSeconds=contact_time,renderer=renderers,meshSilhouettes=silhouettes,rows=report,limits='Original CPU articulated models. Return is an explicitly animated pose bridge, not a demonstration of muscle-actuated standing. No mobile GPU or physical-device evidence.'),indent=2)+'\n')
 print(json.dumps(report))
if __name__=='__main__':
 c=argparse.ArgumentParser();c.add_argument('--out',type=Path,required=True);c.add_argument('--foot-policy',choices=['point','support'],default='support');c.add_argument('--contact-time',type=float,choices=[.009,.02],default=.009);c.add_argument('--render',action='store_true');a=c.parse_args();run(a.out,a.foot_policy,a.contact_time,a.render)
