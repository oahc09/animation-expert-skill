"""Official DragonBones live timeline + exact upstream Pixi CPU mesh method vs native C++."""
import argparse,copy,hashlib,json,subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from tools.db_mesh_ffd import sample
from tools.mesh_quality2d import winding
ROOT=Path(__file__).resolve().parents[1];FIX=ROOT/'fixtures/ffd/dragonbones-cheek.json'
def run(source,pixi,native,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    raw=json.loads(FIX.read_bytes());extreme=copy.deepcopy(raw);extreme['armature'][0]['animation'][0]['ffd'][1]['frame'][1]['vertices']=[2,-1,-4,4]
    neutral=copy.deepcopy(raw)
    for tr in neutral['armature'][0]['animation'][0]['ffd']:
        for k in tr['frame']:k['vertices']=[];k['offset']=0
    results={}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for label,doc in [('base',neutral),('authored',raw),('stress',extreme)]:
            path=root/(label+'.json');path.write_text(json.dumps(doc));official=root/'oracle.json'
            subprocess.run(['node',str(ROOT/'tools/dragonbones-ffd-oracle.mjs'),str(source),str(pixi),str(path),str(official)],check=True)
            ref=json.loads(official.read_bytes());rows=sum(ref['sets'],[]);packets=[];deltaErr=[]
            for r in rows:
                p=sample(doc,'switch',r['frame'],'face');p['world']=r['world']
                assert p['name']==r['name'];deltaErr.append(float(np.max(np.abs(np.ravel(p['sourceDeltas'])-r['sourceDeltas']))))
                packets.append(p)
            path=root/'native.json';path.write_text(json.dumps(packets));outputs=json.loads(subprocess.check_output([str(native),str(path)]))
            traces=[]
            for r,p,op,e in zip(rows,packets,outputs,deltaErr):
                err=float(np.max(np.abs(np.array(op['worldVertices'])-r['worldVertices'])))
                if err>4e-6 or e>1e-6:raise ValueError((label,r['frame'],err,e))
                traces.append(dict(frame=r['frame'],name=p['name'],owner=p['owner'],worldError=err,deltaError=e,spans=op['spans'],staleRejected=op['staleOwnerRejected'],native=op['worldVertices'],official=r['worldVertices']))
            results[label]=traces
    for label in ('authored','stress'):
        for row,w0 in zip(results[label],results['base']):
            row['faces']=winding(w0['native'],row['native'],[0,1,2,0,2,3])
            upstream=winding(w0['official'],row['official'],[0,1,2,0,2,3])
            assert [f['status'] for f in row['faces']]==[f['status'] for f in upstream]
    def counts(rows):
        from collections import Counter
        return dict(Counter(f['status'] for r in rows for f in r.get('faces',[])))
    neutral=results['base'];auth=results['authored'];stress=results['stress']
    if counts(stress).get('FLIPPED',0)<=0 or counts(auth).get('FLIPPED',0)!=0 or counts(auth).get('NEAR_COLLAPSED',0)<=0:raise ValueError('stress/control did not discriminate winding')
    if not all(np.allclose(a['native'],b['native']) for a,b in zip(auth,neutral) if a['frame']>=8):raise ValueError('residual prior attachment')
    comp=dict(source=ref['core'],pixiSlot=ref['pixiBlob'],fixtureSHA256=hashlib.sha256(FIX.read_bytes()).hexdigest(),profiles=['base (all FFD zero)','authored','stress (double second weighted key)'],samplesPerProfile=len(auth),vertexComparisons=sum(len(r['native']) for rs in results.values() for r in rs),maxOfficialDeltaError=max(r['deltaError'] for vals in results.values() for r in vals),maxOfficialWorldVertexError=max(r['worldError'] for vals in results.values() for r in vals),oldOwnerRejections=sum(x['staleRejected'] for x in auth),authoredFaceCounts=counts(auth),stressFaceCounts=counts(stress),minimumRatio=.05,limits='two original authored meshes in DragonBones 5.5 JSON; headless official CPU timeline and Pixi CPU mesh arithmetic; no production atlas, GPU or source export application assessed')
    (out/'report.json').write_text(json.dumps(comp,indent=2)+'\n');(out/'samples.json').write_text(json.dumps(results,separators=(',',':'))+'\n')
    frames=[(lab,next(r for r in results[lab] if r['frame']==t))for lab,t in [('authored',0),('authored',3.125),('authored',4),('stress',4),('authored',8)]]
    pic=Image.new('RGB',(210*len(frames),245),'#14212b');dr=ImageDraw.Draw(pic)
    allXY=np.array([p for _,r in frames for p in r['native']]);lo=allXY.min(0);hi=allXY.max(0);scale=min(175/(hi-lo));colors={'OK':'#367e7c','NEAR_COLLAPSED':'#a57432','FLIPPED':'#b24a61','UNDEFINED_REFERENCE':'#78828d'}
    for i,(label,row) in enumerate(frames):
        def xy(p):return ((i+.5)*210+(p[0]-(hi[0]+lo[0])/2)*scale,106-(p[1]-(hi[1]+lo[1])/2)*scale)
        pts=list(map(xy,row['native']));refpts=list(map(xy,row['official']))
        for ids,f in zip(([0,1,2],[0,2,3]),row['faces']):dr.polygon([pts[k] for k in ids],fill=colors[f['status']],outline='#b4dbe4')
        for x,y in refpts:dr.ellipse((x-3,y-3,x+3,y+3),outline='white')
        dr.text((i*210+12,211),f"{label} f={row['frame']} / {row['name']}",fill='white')
        dr.text((i*210+12,226),'/'.join(f['status']for f in row['faces']),fill='#a9d8d6')
    pic.save(out/'faces.webp',lossless=True)
    return comp
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--core',required=True,type=Path);ap.add_argument('--pixi',required=True,type=Path);ap.add_argument('--native',required=True,type=Path);ap.add_argument('--out',required=True,type=Path);a=ap.parse_args()
    print(json.dumps(run(a.core.resolve(),a.pixi.resolve(),a.native.resolve(),a.out),indent=2))
