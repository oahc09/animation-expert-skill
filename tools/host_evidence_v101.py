"""Check meaning, not merely presence, of the newer functional controls. Thresholds are local to their authored cases."""
def db_pose(v):
 return (v['worldMatrices']==sum(len(r['error']) for r in v['rows'])==1104 and len({r['id'] for r in v['rows']})==272
         and v['failed']==[] and v['maxAbs']==max(max(r['error'].values()) for r in v['rows'])<1e-8)
def db_motion(v):
 for key in ('hold-linear','ease-cubic'):
  rows=v[key]['rows'];refs={};layouts=set()
  for r in rows:
   item=(r['order'],r['at']);layouts.add(r['type']);refs.setdefault(item,{})[r['type']]=(r['sourceAt'],r['world'])
  if layouts!={'json','dbdt'} or len(rows)!=218 or len(refs)!=109:return False
  if not all(set(pair)==layouts and pair['json']==pair['dbdt'] for pair in refs.values()):return False
 return True
def workbench(v):
 c=v['roundTrip'];return (v['inspector']['vertices']==148 and v['inspector']['triangles']==216 and v['optimization']=={'before':4,'after':3} and
  c['originalToEditedPixels']>100 and c['sourceUnchanged'] and c['unknownFieldsUnchanged'] and c['redoPixelDifferences']==c['reimportPixelDifferences']==0 and
  v['weights']['proposal']['decision']=='rejected: stale revision' and v['frameCompare']['changed']>0 and v['cpuProfile']['frames']>=630 and
  v['webAudioClock']['action']=='seek' and v['formatLoss']['frames']==25)
def body(v):
 rows=v['rows'];return (v['mujoco']=='3.3.7' and {r['build'] for r in rows}=={'A','B'} and len(rows)==2 and len(v['meshSilhouettes'])==16 and all(
  r['bodies']==13 and r['hinges']==17 and 0<=r['footResidualMetres']<.01 and r['maxUnreachableHandResidualMetres']>.03
  and r['firstTransitionPoseError']==0 and r['recoveryStartError']<1e-9 and r['replay40StepMaxAbs']<1e-10 and r['contactSteps']>=200 and 0<=r['maxContactPenetrationMetres']<.012 for r in rows))
def camera(v):
 rows=v['takes'];r0=rows['Near focus']['observed'];r1=rows['Far focus']['observed']
 return (len(rows)==9 and v['reducedMotionVsWide']==0 and v['animatedChangedPixels']>50 and all(r['metadata']['glError']==0 for r in rows.values())
  and all(min(r['metadata']['actorBounds'][:2])>=.08 and max(r['metadata']['actorBounds'][2:])<=.92 for r in rows.values())
  and rows['Obstacles']['metadata']['hit'] is not None and rows['Hard cut']['metadata']['velocity']==[0,0,0]
  and r0[0]['edgePixels']<r1[0]['edgePixels'] and r0[2]['edgePixels']>r1[2]['edgePixels'])
def shared_handoff(v):
 rows=v['cuts'];live=v['live'];ticks=live['ticks'];events=live['events'];kinds=[a for a,b in events]
 return (len(rows)==6 and {(r['cut'],r['end']) for r in rows}=={(c,e) for c in (.15,.48,.8) for e in (False,True)} and
  all(r['sameElement'] and r['stale'] is False and r['ok']==r['end'] and r['first']==('complete' if r['end'] else 'cancel') and
   r['twice'] is None and max(abs(r[k]) for k in ('rectJump','velocityJump','radiusJump','radiusVelocityJump','progressJump'))<1e-8 for r in rows) and
  v['sameOwnerPixels']==0 and not v['errors'] and live['identity'] and live['end']['terminal']=='cancel' and
  kinds[0]=='down' and kinds[-2:]==['return','terminal'] and kinds.count('down')==kinds.count('return')==kinds.count('terminal')==1 and kinds.count('move')>=1 and
  events[-1]==['terminal','cancel'] and len(ticks)>=5 and all(b>a for a,b in zip(ticks,ticks[1:])))
CONTROLS={'shared-gesture/report.json':shared_handoff,'dragonbones-source/compare.json':db_pose,'dragonbones-source/motion.json':db_motion,'rig-workbench/report.json':workbench,'articulated-contact/report.json':body,'camera-runtime/report.json':camera}
