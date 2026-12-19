"""Recover split sides from paired ends and fit alternating pier positions."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from onz_slabs import ROOT,D,peak


def sides(walls,group,review):
    ids = {str(s['id']) for hit in group['matches'].values() for s in hit['sides']}
    assert ids==set(review)
    span = np.median([np.linalg.norm(np.subtract(*walls[int(k)][:2])) for k in ids])
    for key in review:
        end,start,base,_ = walls[int(key)]
        a,b = np.array(start),np.array(end)
        chord = b-a
        chain = [int(key)]
        if np.linalg.norm(chord)<.9*span:
            # Follow one short return only if the total width matches its peers.
            nxt, = [i for i,(p,q,l,h) in enumerate(walls) if q==end and l==base
                    and abs(np.linalg.norm(p-a)-span)<.06*span and (p-b)@chord>0]
            chain.append(nxt)
            b = np.array(walls[nxt][0])
            # The survey return includes the projecting north corner.
            # Limit glazing to the repeated width, leaving the excess solid.
            b = a+(b-a)*min(1.,span/np.linalg.norm(b-a))
        if abs(np.linalg.norm(b-a)-span)>1:
            raise ValueError('Check span '+key)
        yield key,a,b,chain


def fit(cloud,a,b,review):
    width = np.linalg.norm(b-a)
    u = (b-a)/width
    x,y = ((cloud[:,:2]-a)@np.array([u,[u[1],-u[0]]]).T).T
    z = cloud[:,2]
    region = (x>1)&(x<width-1)&(abs(y)<1.9)&(z>3)&(z<36)
    # Account for the stepped outline skewing the baseline.
    slope,offset = np.polyfit(x[region],y[region],1)
    wall = region & (abs(y-(slope*x+offset))<.68)
    pitch,score,phase = peak(z[wall],(2.6,3.1))
    first = phase+round((3.9-phase)/pitch)*pitch
    support = [int(np.sum(wall & (abs(z-first-i*pitch)<.68))) for i in range(review['rows'])]
    if not review['photo'] or min(support)<40 or score<.25 or abs(first-3.9)>.22:
        raise ValueError(('Review row support',first,score,support))
    # Narrow returns between horizontal bands change position every other floor.
    bay = (width-.64)/review['bays']
    piers = []
    for row in (0,1):
        gap = first+row*pitch+1.06
        keep = wall & (abs((z-gap+pitch)%(2*pitch)-pitch)<.48)
        phasor = np.mean(np.exp(2j*np.pi*(x[keep]-.32)/bay))
        centre = float((np.angle(phasor)*bay/(2*np.pi))%bay)
        if keep.sum()<60 or abs(phasor)<.18:
            raise ValueError(('Unconfirmed pattern',row,keep.sum(),abs(phasor)))
        piers.append(dict(centre=centre,score=float(abs(phasor)),points=int(keep.sum())))
    diff = piers[1]['centre']-piers[0]['centre']
    if not .85<diff<2.6:
        raise ValueError(('Check alternating phase',diff))
    return dict(start=a.tolist(),end=b.tolist(),pitch=pitch,first=first,score=score,
                row_support=support,piers=piers,bay=bay)


def main(path,check):
    spec = json.loads(path.read_text())
    walls = json.loads((D/spec['walls']).read_text())['walls']
    group = json.loads((D/spec['family']).read_text())
    box = json.loads((ROOT/spec['origin']).read_text())
    pts = np.loadtxt(D/spec['cloud'],delimiter=',',skiprows=1,usecols=(0,1,2))
    pts -= [box['X'],box['Y'],box['z0']]
    tree = cKDTree(pts[:,:2])
    faces = {}
    for key,a,b,chain in sides(walls,group,spec['review']):
        ids = tree.query_ball_point((a+b)/2,np.hypot(np.linalg.norm(b-a)*.5,2))
        f = fit(pts[ids],a,b,spec['review'][key])
        f.update(quads=[walls[k] for k in chain],chain=chain)
        faces[key] = f
        print(chain,round(f['pitch'],3),min(f['row_support']),[round(p['centre'],2) for p in f['piers']])
    if not check:
        with (D/spec['fit']).open('x') as out:
            json.dump(dict(source=spec,faces=faces,skipped={}),out,indent=2)


if __name__=='__main__':
    main(Path(sys.argv[1]),'--check' in sys.argv)
