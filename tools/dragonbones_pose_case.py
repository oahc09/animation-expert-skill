"""Create original source-independent test inputs: four inheritance toggles, reflections, shears, two interpretations of signed scale, and a grandchild."""
import itertools,json,argparse
from pathlib import Path
def cases():
    out=[]
    for mirror,xscale,yscale in [('plain',1.8,.67),('x-negative',-1.8,.67),('y-negative',1.8,-.67),('two-negative',-1.8,-.67)]:
        for rot in [-37,122]:
            for bits in itertools.product([False,True],repeat=4):
                flags=dict(zip(['inheritTranslation','inheritRotation','inheritScale','inheritReflection'],bits))
                root=dict(name='root',transform=dict(x=10,y=-5,rotate=rot,skew=17,scX=xscale,scY=yscale))
                child=dict(name='child',parent='root',transform=dict(x=2,y=3,rotate=28,skew=-7,scX=-.8,scY=1.25),**flags)
                tip=dict(name='tip',parent='child',transform=dict(x=1,y=-.5,rotate=-17,scX=.7,scY=1.4),**{**flags,'inheritRotation':not flags['inheritRotation']})
                out.append(dict(id=mirror+':'+str(rot)+':'+''.join(str(int(v)) for v in bits),document=dict(version='5.5',compatibleVersion='5.5',name='original',armature=[dict(name='probe',bone=[tip,child,root])])))
    import numpy as np
    rng=np.random.default_rng(76)
    for seed in range(144):
        bones=[]
        for j in range(5):
            transform=dict(x=float(rng.uniform(-5,5)),y=float(rng.uniform(-3,7)),rotate=float(rng.uniform(-179,179)),skew=float(rng.uniform(-29,29)),scX=float(rng.choice([-1,1])*rng.uniform(.24,3)),scY=float(rng.choice([-1,1])*rng.uniform(.3,2)))
            flags={k:bool(rng.integers(2)) for k in ['inheritTranslation','inheritRotation','inheritScale','inheritReflection']}
            bones.append(dict(name='b'+str(j),transform=transform,**({'parent':'b'+str(j-1)} if j else {}),**flags))
        out.append(dict(id='five-deep:'+str(seed),document=dict(version='5.5',compatibleVersion='5.5',name='original',armature=[dict(name='probe',bone=bones[::-1])])))
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(cases(),separators=(',',':'))+'\n')
