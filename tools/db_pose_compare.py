import argparse,json
from pathlib import Path
import numpy as np
from tools.rig_import import setup
from tools.dragonbones_pose_case import cases
def run(source,out):
    oracle=json.loads(source.read_text());v=cases();rows=[]
    for case,truth in zip(v,oracle['rows'],strict=True):
        assert case['id']==truth['id'];d=setup(case['document'],'dragonbones',[])
        error={k:float(np.abs(np.asarray(m)-np.asarray(truth['world'][k])).max()) for k,m in d['world'].items()}
        rows.append(dict(id=case['id'],error=error))
    boneNames=[];matrices=np.zeros((len(v),5,6));present=np.zeros((len(v),5),bool);ids=[]
    from PIL import Image,ImageDraw
    board=Image.new('RGB',(4*190,2*155),'#152730');draw=ImageDraw.Draw(board)
    for i,(case,row) in enumerate(zip(v,oracle['rows'])):
        names=list(row['world']);boneNames.append(names+['']*(5-len(names)));ids.append(case['id'])
        for j,name in enumerate(names):matrices[i,j]=row['world'][name];present[i,j]=True
    out.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out.parent/'golden.npz',ids=np.array(ids),names=np.array(boneNames),matrix=matrices,used=present)
    for pane,i in enumerate([0,15,32,47,64,79,96,111]):
        case=v[i];ir=setup(case['document'],'dragonbones',[]);x0=(pane%4)*190;y0=(pane//4)*155;draw.text((x0+3,y0+4),case['id'],fill='#ebdba4')
        def pt(x,y):return (int(x0+38+7.4*x),int(y0+84-7.4*y))
        for k,m in ir['world'].items():
            a,b,c,d,x,y=m;o=pt(x,y);h=pt(x+2*a,y+2*c);vert=pt(x+2*b,y+2*d)
            if k!='root':par='root' if k=='child' else 'child';z=ir['world'][par];draw.line([pt(*z[-2:]),o],fill='#697a7f')
            draw.line([o,h],fill='#ec9166',width=2);draw.line([o,vert],fill='#5bd1c1',width=2);draw.ellipse((o[0]-2,o[1]-2,o[0]+2,o[1]+2),fill='#f5f1df')
        m=ir['world']['child'];draw.text((x0+3,y0+133),'child det = '+format(m[0]*m[3]-m[1]*m[2],'.3f'),fill='#dce7ea')
    board.save(out.parent/'axes.webp',lossless=True)
    bad=[r for r in rows if max(r['error'].values())>1e-7];worst=max(max(r['error'].values()) for r in rows);print('rows',len(rows),'different',len(bad),'max',worst,'examples',bad[:3])
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(dict(officialCore=oracle['core'],upstreamCommit=oracle['commit'],rows=rows,maxAbs=worst,worldMatrices=int(present.sum()),failed=bad,scope='5.5 setup data, root/child/grandchild, yDown source, no surfaces or armature flipping; world converted to the owned Y-up basis.'),indent=2)+'\n')
    if bad:raise SystemExit(1)
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--oracle',type=Path,required=True);c.add_argument('--out',type=Path,required=True);a=c.parse_args();run(a.oracle,a.out)
