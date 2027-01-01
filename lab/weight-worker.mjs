// Estimate a local smoothing update; accept only on the submitting editor revision.
self.onmessage=({data:{vertices,faces,weights,index,ticket}})=>{const peers=new Set;
 for(const f of faces)if(f.includes(index))for(const v of f)if(v!==index)peers.add(v);
 let total=0,sum=0;for(const v of peers){const d=Math.hypot(vertices[v][0]-vertices[index][0],vertices[v][1]-vertices[index][1]);if(d>1e-8){sum+=weights[v]/d;total+=1/d;}}
 self.postMessage({ticket,index,next:total?sum/total:weights[index],peers:peers.size});};