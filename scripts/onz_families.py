"""Find repeats of one reviewed paired-balcony end and group its neighbouring walls.

Use a single seed from a paired_balconies manifest. Other reviews are used only
by --compare, after prediction. Side-wall signatures are for review, never an
instruction to copy the balcony pattern around the corner.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from onz_slabs import ROOT, D, balcony_fit, peak


def side_signature(i,wall,tree,cloud,seed):
    end,start = np.array(wall[:2])
    length = np.linalg.norm(end-start)
    u = (end-start)/length
    ids = tree.query_ball_point((start+end)/2,np.hypot(length/2,1.5))
    p = cloud[ids]
    x,y = (p[:,:2]-start)@u,(p[:,:2]-start)@[u[1],-u[0]]
    lo,hi = seed['z_range']
    keep = (x>0)&(x<length)&(abs(y)<1.5)&(p[:,2]>lo)&(p[:,2]<hi)
    x,z = x[keep],p[keep,2]
    result = dict(id=i,length=round(length,2),points=len(z),status='needs photo review')
    if len(z)<400:
        return result
    pitch,score,_ = peak(z,(2.5,3.3))
    # A missing scan interval is not a blank wall. Save coverage separately.
    counts,_ = np.histogram(x,bins=round(length),range=(0,length))
    result.update(pitch=round(pitch,3),strength=round(score,3),
                  coverage=round(float(np.mean(counts>=8)),3))
    return result


def detect(spec,seed):
    box = json.loads((ROOT/spec['origin']).read_text())
    pts = np.loadtxt(D/spec['cloud'],delimiter=',',skiprows=1,usecols=(0,1,2))
    pts -= [box['X'],box['Y'],box['z0']]
    tree = cKDTree(pts[:,:2])
    walls = json.loads((D/spec['walls']).read_text())['walls']
    x0,y0,x1,y1 = spec['bounds']
    incoming,outgoing = defaultdict(list),defaultdict(list)
    for i,(p,q,lo,hi) in enumerate(walls):
        if all(x0<=x<=x1 and y0<=y<=y1 for x,y in (p,q)):
            incoming[tuple(q)].append(i)
            outgoing[tuple(p)].append(i)
    delta = np.subtract(seed['end'],seed['start'])
    width = np.linalg.norm(delta)
    axis = delta/width
    matches,skipped = {},{}
    for joint,ends in incoming.items():
        for i in ends:
            for j in outgoing.get(joint,[]):
                a,b = np.array(walls[j][1]),np.array(walls[i][0])
                # Directed face pair with the reviewed orientation and scale.
                span = np.linalg.norm(b-a)
                if abs(span-width)>1.7 or (b-a)@axis<.98*span:
                    continue
                if min(np.linalg.norm(joint-a),np.linalg.norm(joint-b))<3:
                    continue
                if abs(walls[i][2]-walls[j][2])>.25:
                    continue
                ids = tree.query_ball_point((a+b)/2,np.hypot(span/2,2))
                try:
                    f = balcony_fit(pts[ids],a,b,seed)
                except ValueError as exc:
                    skipped[f'{i}+{j}'] = str(exc)
                    continue
                sides = []
                for k in incoming.get(tuple(b),[]):
                    if abs(walls[k][2]-walls[i][2])>.25:
                        continue
                    v = np.subtract(walls[k][0],b)
                    length = np.linalg.norm(v)
                    if 1.1*span<length<2.3*span and abs(v@axis)<.22*length:
                        sides.append(side_signature(k,walls[k],tree,pts,seed))
                if str(i) in matches:
                    raise ValueError(f'Ambiguous neighbour at {i}')
                matches[str(i)] = dict(adjacent=j,fit=f,sides=sides)
    # Lower walls and parapet fragments can see exactly the same cloud.
    # Keep the pair spanning the greatest shared height at each location.
    def height(key):
        i,j = int(key),matches[key]['adjacent']
        return min(walls[i][3],walls[j][3])-max(walls[i][2],walls[j][2])
    unique = {}
    for key in sorted(matches,key=height,reverse=True):
        candidate = matches[key]['fit']
        duplicate = next((k for k,m in unique.items() if all(
            np.linalg.norm(np.subtract(candidate[p],m['fit'][p]))<2
            for p in ('start','end'))),None)
        if duplicate:
            skipped[key] = 'stacked with '+duplicate
        else:
            unique[key] = matches[key]
    sides = [s for m in unique.values() for s in m['sides']]
    measured = [s for s in sides if s.get('coverage',0)>.8 and s.get('strength',0)>.18]
    if len(measured)>=3:
        width = np.median([s['length'] for s in measured])
        pitch = np.median([s['pitch'] for s in measured])
        for s in measured:
            s['review_group'] = ('repeated side' if abs(s['length']/width-1)<.1
                                 and abs(s['pitch']-pitch)<.06 else 'separate review')
    return dict(matches=unique,skipped=skipped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('seed')
    parser.add_argument('--compare',action='store_true')
    parser.add_argument('--report',type=Path)
    args = parser.parse_args()
    spec = json.loads(args.manifest.read_text())
    if spec.get('pattern')!='paired_balconies':
        parser.error('expected a paired_balconies seed')
    data = detect(spec,spec['review'][args.seed])
    hits = data['matches']
    if args.seed not in hits:
        raise ValueError('Seed missing from matches')
    data.update(seed=args.seed,source=args.manifest.name,
                limits='Geometry and LiDAR candidates only. Check imagery before modelling.')
    if args.compare:
        baseline = json.loads((D/spec['fit']).read_text())['faces']
        assert set(hits)==set(baseline), (set(hits),set(baseline))
        for key,m in hits.items():
            assert m['adjacent']==spec['review'][key]['adjacent']
            for field in ('pitch','opening','start','end','row_support'):
                np.testing.assert_allclose(m['fit'][field],baseline[key][field],atol=1e-6)
        data['checked_against'] = spec['fit']
    for i,m in hits.items():
        print(i,m['adjacent'],round(m['fit']['pitch'],3),m['sides'])
    print(len(hits),'matches,',len(data['skipped']),'rejected')
    if args.report:
        with args.report.open('x') as stream:
            json.dump(data,stream,indent=2)


if __name__=='__main__':
    main()
