"""Materialize either delivered editable patch on its pinned, locally supplied licensed source."""
import argparse,json
from pathlib import Path
import numpy as np
from tools import robot_motion as rm
from tools.fox_motion import Fox,JOINTS,SHA
def apply(asset,file,out):
    if out.exists():raise FileExistsError(out)
    fx=Fox(asset); edit=json.loads(file.read_text())
    suffix=edit['suffix']
    if edit['sourceSHA256']!=SHA or edit['joints']!=JOINTS or suffix not in ['__safe_gap','__model_support'] or edit['rateHz']!=30:raise ValueError('wrong actor, joints, rate or edit')
    start=edit['startFrame'];name=edit['sourceClip'];ts,pose=fx.sequences[name];r=np.asarray(edit['rotationsXYZW'],float);keep=np.asarray(edit['keep'])
    if keep.dtype!=np.bool_ or keep.shape!=(13,8) or not np.array_equal(keep[:,0],np.r_[np.ones(4,bool),np.zeros(5,bool),np.ones(4,bool)]) or not (keep==keep[:,0:1]).all():raise ValueError('invalid mask')
    if not isinstance(start,int) or start<0 or start+len(keep)>len(ts) or r.shape!=(13,8,4) or not np.isfinite(r).all() or np.abs(np.linalg.norm(r,axis=-1)-1).max()>1e-5:raise ValueError('invalid rotation')
    if not np.allclose(r[keep],pose[1][start:start+13,JOINTS][keep],atol=2e-7,rtol=0):raise ValueError('attempt to overwrite protected observations')
    rm.export(asset,out,fx.g,fx.samples,name,ts,r,keep,start,joints=JOINTS,edit_name=suffix)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--asset',type=Path,required=True);a.add_argument('--patch',type=Path,required=True);a.add_argument('--out',type=Path,required=True);o=a.parse_args();apply(o.asset,o.patch,o.out)
