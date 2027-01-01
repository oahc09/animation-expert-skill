"""Bind the actual two 3-D Case L actor solves to a time-addressable browser replay; no rendered frames baked."""
import argparse,json
from pathlib import Path
from tools.camera_character import Actor
def run(out):
 actors=[Actor(.88,-.32),Actor(1.12,.32)];frames=[];bones=None
 for i in range(241):
  t=i/120;o=[a.solve(t,t*.4,i,.4)[0] for a in actors]
  if i%4==0:
   bones=list(o[0]);frames.append([[[round(float(x),5) for x in r[k]] for k in bones] for r in o])
 c=[('hip','chest'),('chest','head')]
 for s in ['0','1']:c.extend([('hip','hip'+s),('hip'+s,'knee'+s),('knee'+s,'foot'+s),('chest','arm'+s),('arm'+s,'elbow'+s),('elbow'+s,'hand'+s)])
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(dict(fps=30,bones=bones,links=[[bones.index(i),bones.index(j)] for i,j in c],frames=frames),separators=(',',':'))+'\n')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);run(p.parse_args().out)
