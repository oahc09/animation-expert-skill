"""Compute weights on an occupied 3-D volume, then sample them on a production mesh."""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from tools.mesh_rig import occupancy
from tools.volumetric_binding import voxel_graph, validate_handles, graph_weights, inverse_weights, segment_distances, normalize

def fit_volume(points,triangles,segments,res=40,*,bounded=False):
    p=np.asarray(points,float);faces=np.asarray(triangles)
    if p.ndim!=2 or p.shape[1]!=3 or faces.ndim!=2 or faces.shape[1]!=3 or not np.issubdtype(faces.dtype,np.integer) or not len(faces) or faces.min()<0 or faces.max()>=len(p):raise ValueError('indexed triangle mesh required')
    lo,hi,orig,step,shell,occupied=occupancy(p[faces],res)
    cells,G=voxel_graph(occupied,[step]*3);world=orig+cells*step
    d=segment_distances(world,segments);surf_d=segment_distances(p,segments)
    # Each seed must identify a bone independently: Voronoi ownership and interior segment samples avoid coincident endpoints.
    mid=np.mean(segments,axis=1);cost=d+.17*np.linalg.norm(world[:,None]-mid,axis=2)
    owner=cost.argmin(1);groups=[]
    for i in range(len(segments)):
        ix=np.flatnonzero(owner==i)
        if not len(ix):raise ValueError('bone has no distinguishable occupied seed: '+str(i))
        ix=ix[np.argsort(cost[ix,i],kind='stable')];best=cost[ix[0],i]
        groups.append(ix[cost[ix,i]<=best+step*.8][:10])
    hs,h=validate_handles(G,groups);field=graph_weights(G,groups)
    target=np.zeros_like(field)
    for i,a in enumerate(hs):target[a,i]=1
    # Positive conductance, volume Dirichlet graph diffusion. Distinguish from cotangent pose-space BBW.
    free=np.setdiff1d(np.arange(len(cells)),h)
    K=sparse.csgraph.laplacian(G).tocsr()
    if len(free):target[free]=spsolve(K[free,:][:,free].tocsc(),-K[free,:][:,h]@target[h])
    heat=normalize(target)
    tree=cKDTree(world);dist,idx=tree.query(p,k=min(4,len(world)))
    if dist.ndim==1:dist=dist[:,None];idx=idx[:,None]
    w=inverse_weights(dist)
    sample=lambda F:normalize(np.einsum('ij,ijk->ik',w,F[idx]))
    diag=dict(resolution=res,components=int(sparse.csgraph.connected_components(G,directed=False,return_labels=False)),surface=int(shell.sum()),sealed=int((occupied&~shell).sum()),voxels=len(world),seeds=[len(s) for s in groups],maxVertexToVoxelWorldDistance=float(dist[:,0].max()),footprint=step)
    result=dict(segment=inverse_weights(surf_d),volume=sample(field),heat=sample(heat))
    if bounded:
        from tools.bounded_voxel import solve
        bbw,diag['boundedBiharmonic']=solve(G,groups,heat)
        result['voxelBbw']=sample(bbw)
    return result,diag
