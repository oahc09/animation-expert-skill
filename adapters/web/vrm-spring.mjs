// Closest point parameter on a closed segment, including a collapsed capsule.
export function capsuleFraction(ax,ay,az,bx,by,bz,px,py,pz) {
  const x=bx-ax,y=by-ay,z=bz-az,n=x*x+y*y+z*z;
  return n<=1e-24?0:Math.min(1,Math.max(0,((px-ax)*x+(py-ay)*y+(pz-az)*z)/n));
}

/** VRMC_springBone 1.0 adapter for root/world-history sphere/capsule chains on rigid transforms.
 * The optional renderer supplies Three.js math and glTF nodes. No dependency on a vendor solver. */
export function springProfile(T, ext, nodes) {
  if (ext?.specVersion!=='1.0') throw Error('unsupported spring profile');
  const vec=(a=[0,0,0])=>new T.Vector3(...a), point=n=>new T.Vector3().setFromMatrixPosition(n.matrixWorld);
  const get=i=>{if (!Number.isInteger(i)||!nodes[i])throw Error('missing rig node');return nodes[i];};
  const finite=(v,def,hi=Infinity)=>{v=v??def;if(!Number.isFinite(v)||v<0||v>hi)throw Error('invalid spring scalar');return v;};
  const v3=(a,d=[0,0,0])=>{a=a??d;if(!Array.isArray(a)||a.length!==3||!a.every(Number.isFinite))throw Error('invalid rig vector');return vec(a);};
  const colliders=(ext.colliders??[]).map(item=>{
    const form=item.shape??{},kind=Object.keys(form)[0],sh=form[kind];
    if (!['sphere','capsule'].includes(kind)||Object.keys(form).length!==1||item.extensions)throw Error('unsupported collider');
    return {node:get(item.node),from:v3(sh.offset),to:kind==='capsule'?v3(sh.tail):null,r:finite(sh.radius,0)};
  });
  const groups=(ext.colliderGroups??[]).map(g=>g.colliders.map(i=>{if(!colliders[i])throw Error('unknown collider');return colliders[i];}));
  const rows=[],owned=new Set();for(const chain of ext.springs??[]){
    if(chain.center!==undefined||chain.extensions||chain.joints.length<2)throw Error('unsupported center/extension/chain');
    const contact=(chain.colliderGroups??[]).flatMap(i=>{if(!groups[i])throw Error('unknown collider group');return groups[i];});
    for(let i=0;i<chain.joints.length-1;i++){
      const spec=chain.joints[i],node=get(spec.node),child=get(chain.joints[i+1].node);
      if(child.parent!==node||owned.has(node)||spec.extensions||!node.parent)throw Error('unsupported indirect/overlapping/constrained chain');
      const sub=child.position.clone();if(sub.lengthSq()<1e-16)throw Error('zero-length spring joint');
      let depth=0;for(let n=node;n;n=n.parent){depth++;if(Math.abs(n.scale.x-1)>1e-5||Math.abs(n.scale.y-1)>1e-5||Math.abs(n.scale.z-1)>1e-5)throw Error('scaled/world-radius rig not supported');}
      rows.push({node,child,sub,bind:node.quaternion.clone(),initial:node.matrix.clone(),depth,contact,id:spec.node,
        stiffness:finite(spec.stiffness,1),drag:finite(spec.dragForce,.4,1),gravity:v3(spec.gravityDir,[0,-1,0]).multiplyScalar(finite(spec.gravityPower,0)),radius:finite(spec.hitRadius,0)});
      owned.add(node);
    }
  }
  for(const c of colliders)for(let n=c.node;n;n=n.parent)if(owned.has(n))throw Error('collider depends on active spring');
  rows.sort((a,b)=>a.depth-b.depth||a.id-b.id);
  let collisions=0,samples=0,collapsed=0;
  function reset(){collisions=0;samples=0;collapsed=0;
    for(const r of rows){r.node.quaternion.copy(r.bind);r.node.updateMatrix();r.node.updateWorldMatrix(true,false);r.cur=r.sub.clone().applyMatrix4(r.node.matrixWorld);r.prev=r.cur.clone();}
  }
  function step(dt,{skipContacts=false,profile="three-vrm-3.7"}={}){
    if(!Number.isFinite(dt)||dt<0)throw Error('invalid spring timestep');if(dt===0)return;
    if(!['three-vrm-3.7','rigid-length'].includes(profile))throw Error('unknown spring clock mode');
    // The installed vendor reads the child position cached at tick entry; explicitly snapshot it.
    // Recomputing both ends after solving its parent is a different (constant-length) algorithm.
    const entry=new Map(rows.map(r=>[r.child,point(r.child)]));
    for(const r of rows){
      r.node.updateMatrix();r.node.updateWorldMatrix(true,false);
      if(profile==='rigid-length')r.child.updateWorldMatrix(false,false,true);
      const basis=r.node.parent.matrixWorld.clone().multiply(r.initial),pivot=point(r.node),axis=r.sub.clone().normalize(),span=(profile==='rigid-length'?point(r.child):entry.get(r.child)).distanceTo(pivot);
      const next=r.cur.clone().addScaledVector(r.cur.clone().sub(r.prev),1-r.drag)
           .addScaledVector(axis.clone().transformDirection(basis),dt*r.stiffness).addScaledVector(r.gravity,dt);
      function project(){const dir=next.clone().sub(pivot);
        if(dir.lengthSq()<1e-22){collapsed++;dir.copy(axis).transformDirection(basis);}
        next.copy(pivot).addScaledVector(dir.normalize(),span);
      }
      project();
      if(!skipContacts)for(const c of r.contact){
        c.node.updateWorldMatrix(true,false);const a=c.from.clone().applyMatrix4(c.node.matrixWorld);
        if(c.to){const end=c.to.clone().applyMatrix4(c.node.matrixWorld);
          a.lerp(end,capsuleFraction(a.x,a.y,a.z,end.x,end.y,end.z,next.x,next.y,next.z));}
        const outward=next.clone().sub(a),distance=outward.length(),sum=c.r+r.radius;
        if(distance<sum){if(distance<1e-12){collapsed++;outward.copy(axis).transformDirection(basis);}else outward.multiplyScalar(1/distance);
          next.addScaledVector(outward,sum-distance);project();collisions++;}
      }
      const childDir=next.clone().applyMatrix4(basis.clone().invert()).normalize();
      r.node.quaternion.copy(r.bind).multiply(new T.Quaternion().setFromUnitVectors(axis,childDir));r.node.updateMatrix();r.node.updateWorldMatrix(false,false);
      r.prev=r.cur;r.cur=next;samples++;
    }
  }
  // World-space history must follow an explicit teleport; ordinary motion must retain inertia.
  function translateHistory(delta){const offset=v3(delta);for(const r of rows){r.cur.add(offset);r.prev.add(offset);}}
  reset();return {reset,step,translateHistory,inspect:id=>{const r=rows.find(x=>x.id===id);return {cur:r.cur.toArray(),prev:r.prev.toArray(),p:point(r.node).toArray(),len:r.child.getWorldPosition(vec()).distanceTo(point(r.node)),bind:r.bind.toArray()};},get ids(){return rows.map(r=>r.id);},get stats(){return {joints:rows.length,colliders:colliders.length,samples,collisions,collapsed};}};
}
