"""Recompute against measured project observations: no hidden trajectories are supplied to the estimator."""
import argparse,hashlib,json
from pathlib import Path
from tools.track_parameter_audit import estimate,audit
ROOT=Path(__file__).resolve().parents[1]
def run(out,track,asset):
    out.mkdir(parents=True,exist_ok=False);base=ROOT/'reports/v1.0.1/host'
    tracks=json.loads((base/'reference-edit/tracks.json').read_text());data=json.loads(track.read_bytes());rows=data['points']; names=[q['part']+str(j).zfill(2) for j,q in enumerate(rows[0]['points'])]
    from tools.robot_raster import RobotRaster
    time=RobotRaster(asset,384,318).seq['Wave'][0]
    def motion(i):
        def r(f):
            p=f['points'][i];return {'atUs':int(round(time[f['sourceFrame']]*1e6)),'xy':p.get('cameraStabilized')}
        return [r(f) for f in rows]
    sequences=[('translation',tracks,29,41,45,61)] # After seven occluded frames: 12 training / 4 selection / 16 independent audit frames
    sequences.extend((name,motion(i),16,22,26,32) for i,name in enumerate(names))
    frozen={k:estimate(v[start:a],v[a:b]) for k,v,start,a,b,c in sequences}
    def dump(p,d):p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
    dst=out/'frozen.json';dump(dst,frozen);readback=json.loads(dst.read_bytes())
    results={k:audit(readback[k],v[b:c]) for k,v,start,a,b,c in sequences}
    # True loss of all image data is a documented refusal, not a low-error forecast.
    flat=[{'atUs':s['atUs'],'xy':None} for s in tracks];no=estimate(flat[:30],flat[30:45]);assert no['decision']=='UNKNOWN'
    # Explicit negative test: fake future labels may alter evaluation but never the already frozen estimation.
    future=[dict(r,xy=[r['xy'][0]+60,r['xy'][1]]) for r in tracks[45:]]
    crossgap=estimate(tracks[:30],tracks[30:45]);assert crossgap['decision']=='UNKNOWN'
    changed=audit(readback['translation'],future)
    assert results['translation']['decision']=='SCORED' and results['translation']['rmsePx']<=1 and changed['rmsePx']>59
    from tools.audit_wave_future import score
    surface=score(asset,data,readback)
    dump(out/'audit.json',{'frozenSHA256':hashlib.sha256(dst.read_bytes()).hexdigest(),'observedScores':results,'separateSurfaceScores':surface,'causalTrackSHA256':hashlib.sha256(track.read_bytes()).hexdigest(),'flat':no,'discontinuousPriorWindow':crossgap,'unseenRevisedLabelsNegativeControl':changed,'scope':'Wave RGB observations are causal (first frame only), separately compared with original triangle/ray world coordinates on six subsequent frames. Occlusion makes one continuous window unscoreable; no missing samples counted as predictions.'})
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('causal_wave_track',type=Path);p.add_argument('asset',type=Path);args=p.parse_args();run(args.out,args.causal_wave_track,args.asset)
