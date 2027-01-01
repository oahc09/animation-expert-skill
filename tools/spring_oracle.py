"""Independent 80-decimal matrix-exponential oracle, deliberately not the implementation's damping branches."""
import argparse,json
from pathlib import Path
import mpmath as mp

def write(path):
    mp.mp.dps=80;r=[]
    for z in ['0.2','0.999999','1','1.000001','2']:
        for t in ['0','0.001','0.1','0.5','2']:
            for x,v,target in [('1','0','0'),('-0.4','2.1','0.7')]:
                w=mp.mpf(10);matrix=mp.matrix([[0,1],[-w*w,-2*w*mp.mpf(z)]])
                out=mp.expm(matrix*mp.mpf(t))*mp.matrix([mp.mpf(x)-mp.mpf(target),mp.mpf(v)])
                r.append(dict(x=x,v=v,target=target,w='10',z=z,t=t,exactX=mp.nstr(out[0]+mp.mpf(target),70),exactV=mp.nstr(out[1],70)))
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(dict(precision=80,method='mpmath expm on 2x2 first-order ODE',rows=r),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);write(p.parse_args().out)
