"""Calibrate Warsaw Obliview exports against the local 2025 orthophoto and heights.
Pixels use north-up axes after rotating each full export clockwise by its view index.
"""
import os, sys, json
from pathlib import Path
if sys.platform == "win32" and (Path(sys.executable).parents[2]/"bin").exists():
    dll=os.add_dll_directory(str(Path(sys.executable).parents[2]/"bin"))
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter as blur
from scipy.signal import fftconvolve


ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'data/work'
D=ROOT/'output/diagnostics'
Image.MAX_IMAGE_PIXELS=150000000
centres=np.array([[6470,3940],[2920,6770],[5670,4188],[5100,6230]])
def photo(i,div=1):
    a=Image.open(WORK/f'obl2022/{"NESW"[i]}.jpeg')
    a.draft("RGB",tuple(int(t/div) for t in a.size))
    return a.rotate(-90*i,expand=True) if i else a

def prepare(a):
    g=np.array(a.convert('L'),dtype='f')
    p=blur(g,.7)-blur(g,3.)
    return p/np.sqrt(20+blur(p*p,5))

def match(A,B,mask):
    def cc(t,p):
        return fftconvolve(t,p[::-1,::-1],mode='valid')
    T=A*mask
    s=cc(B,T)/np.sqrt((cc(B*B,mask)+10)*((T*T).sum()+1))
    v,u=np.unravel_index(s.argmax(),s.shape)
    return u,v,s[v,u]

def detect(i,scale=12.55,div=7):
    a=photo(i,4)
    b=prepare(a.resize(tuple(round(x*4/div) for x in a.size)))
    ppm=scale/div
    side=round(700*ppm)
    g=prepare(Image.open(WORK/'onz/ortho_10cm.jpg').resize((side,side)))
    z=np.load(WORK/'onz/hmap_1m.npy')+np.load(WORK/'onz/dtm_1m.npy')[:700,:700]
    h=np.array(Image.fromarray(z.astype('f')).resize((side,side),Image.Resampling.NEAREST))
    step=round(36*ppm)
    d=round(18*ppm)
    border=round(38*ppm)
    shift=np.array([[0,-1],[1,0],[0,1],[-1,0]])[i]
    hits=[]
    for y in range(d,side-d,step):
        for x in range(d,side-d,step):
            block=np.s_[y-d:y+d,x-d:x+d]
            t=h[block]
            for z0 in [0,*[j*4+2 for j,n in enumerate(np.bincount((t.clip(0)//4).astype(int).ravel())) if n>t.size*.22 and j]]:
                mask=(abs(t-z0)<(3 if z0 else 2)).astype('f')
                if mask.mean()<.22:continue
                level=float(np.median(t[mask>0]))
                xy=np.array([x,y])-side/2
                guess=centres[i]/div+xy+shift*ppm*level
                l,r=np.maximum(0,(guess-border-d).astype(int))
                patch=b[r:int(guess[1])+border+d,l:int(guess[0])+border+d]
                if min(patch.shape)<2*d:continue
                u,v,s=match(g[block],patch,mask)
                hits.append([xy[0]/ppm,-xy[1]/ppm,level,(l+d+u)*div,(r+d+v)*div,s])
    return np.array(hits)


def fit(h,i):
    # Reject false matches in repeating blocks. Fit horizontal registration at
    # ground level separately from parallax, which varies across mosaic seams.
    h=h[h[:,5]>.26]
    X=np.c_[np.ones(len(h)),h[:,:3]]
    Y=h[:,3:5]
    rng=np.random.default_rng(42)
    sel=rng.integers(len(X),size=(12000,4))
    sel=sel[abs(np.linalg.det(X[sel]))>1e5]
    m=np.linalg.solve(X[sel],Y[sel])
    e=np.linalg.norm(X@m-Y,axis=2)
    err=e[(e<55).sum(1).argmax()]
    for tol in (55,22,12):
        ok=err<tol
        c=np.linalg.lstsq(X[ok],Y[ok],rcond=None)[0]
        err=np.linalg.norm(X@c-Y,axis=1)
    ground=(X[:,3]<2)&(err<45)
    m=np.linalg.lstsq(X[ground,:3],Y[ground],rcond=None)[0]
    direct=np.array([[0,-13],[12,0],[0,13],[-13,0]])[i]
    for _ in range(3):
        q=Y-X[:,:3]@m-X[:,3:4]*direct
        ground=(abs(X[:,3])<2)&(np.linalg.norm(q,axis=1)<15)
        m=np.linalg.lstsq(X[ground,:3],(Y-X[:,3:4]*direct)[ground],rcond=None)[0]
    rates=(Y-X[:,:3]@m)/np.maximum(X[:,3:4],1)
    keep=(np.linalg.norm(rates-direct,axis=1)<3.6)&(X[:,3]>16)
    assert ground.sum()>20 and keep.sum()>20
    print('NESW'[i],ground.sum(),'ground matches, median px',round(float(np.median(np.linalg.norm(q[ground],axis=1))),2),keep.sum(),'roof matches')
    return dict(matrix=m.tolist(),roof=np.c_[X[keep,1:],rates[keep],h[keep,5]].tolist(),
                ground=int(ground.sum()),median_px=float(np.median(np.linalg.norm(q[ground],axis=1))))

if __name__=='__main__':
    target=D/'ONZ_registration.json'
    if target.exists(): raise FileExistsError(target)
    result=[]
    for i,k in enumerate('NESW'):
        cache=D/f'ONZ_matches_125_{k}.npy'
        result.append(fit(np.load(cache) if cache.exists() else detect(i),i))
    with target.open('x') as f:json.dump(result,f)
