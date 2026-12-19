"""usage: calibrate_ukosne.py NAME -> data/work/NAME/ukosne/shifts.json : per set shift in LOCAL METRES per metre of height (kx,ky) (roof displacement vs nadir set O)."""
import sys, json, numpy as np, cv2, rasterio
name=sys.argv[1]; R="D:/QGIS/flight_animation/data/"; W=R+f"work/{name}/"; aff=json.load(open(W+"ukosne/affine.json")); A=np.array(aff["A"]); box=json.load(open(W+"box.json"))
bm=rasterio.open(W+"bld_max_050.tif"); a=bm.read(1).astype("float32"); a[a==-9999]=np.nan
dt=rasterio.open(W+"dtm_050.tif").read(1).astype("float32"); dt[dt==-9999]=np.nan
H=a-dt; tr=bm.transform
sc=2  # downsample mosaics for matching
gray={k:cv2.cvtColor(cv2.imread(W+f"ukosne/{k}.jpg"),cv2.COLOR_BGR2GRAY) for k in "NESWO"}
def edge(g):
    g=cv2.GaussianBlur(g.astype(np.float32),(0,0),1.2); m=cv2.magnitude(cv2.Sobel(g,cv2.CV_32F,1,0),cv2.Sobel(g,cv2.CV_32F,0,1)); m=cv2.GaussianBlur(m,(0,0),2.0); return np.clip(m/ (np.percentile(m,99)+1e-6)*255,0,255).astype(np.uint8)
g2={k:edge(cv2.resize(v,None,fx=1/sc,fy=1/sc,interpolation=cv2.INTER_AREA)) for k,v in gray.items()}
NOM={"N":(0,1),"E":(1,0),"S":(0,-1),"W":(-1,0)}   # nominal roof-shift direction (local x,y)
Linv=np.linalg.inv(A[:2,:2].T)
def loc2px(x,y): return np.array([x,y,1.0])@A     # -> (u,v) full-res mosaic px
# candidate roof patches: 16 m grid in the central +-95 m, flat roof >=12 m high
cands=[]
for lx in range(-100,101,8):
    for ly in range(-100,101,8):
        X=box["X"]+lx; Y=box["Y"]+ly; c0,r0=~tr*(X-6,Y+6); c1,r1=~tr*(X+6,Y-6); c0,r0,c1,r1=map(int,(c0,r0,c1,r1))
        p=H[r0:r1,c0:c1]
        if p.size==0 or np.isnan(p).mean()>0.1: continue
        if np.nanmedian(p)>=10 and np.nanstd(p)<1.6: cands.append((lx,ly,float(np.nanmedian(p))))
    print('candidate roof patches',len(cands))
res={}
for k in "NESW":
    rows=[]
    for lx,ly,h in cands:
        u,v=loc2px(lx,ly); half=int(6*21.85/sc)
        cu,cv=int(u/sc),int(v/sc)
        T=g2["O"][cv-half:cv+half,cu-half:cu+half]
        if T.shape!=(2*half,2*half) or T.std()<10: continue
        R_=int(1.6*h*21.85/sc)+half   # max shift 1.6 m/m
        y0,y1,x0,x1=max(cv-R_,0),min(cv+R_,g2[k].shape[0]),max(cu-R_,0),min(cu+R_,g2[k].shape[1])
        S=g2[k][y0:y1,x0:x1]
        if S.shape[0]<2*half+2 or S.shape[1]<2*half+2: continue
        m=cv2.matchTemplate(S,T,cv2.TM_CCOEFF_NORMED)
        # restrict to physically possible shifts: direction within 40 deg of nominal, |k| in [0.5,1.5]
        jj,ii=np.mgrid[0:m.shape[0],0:m.shape[1]]; dpx=np.stack([(x0+ii+half-cu)*sc,(y0+jj+half-cv)*sc],-1); dl=dpx@Linv.T
        kk=dl/h; kn=np.hypot(kk[...,0],kk[...,1]); cosang=(kk[...,0]*NOM[k][0]+kk[...,1]*NOM[k][1])/(kn+1e-9)
        m=np.where((kn>0.5)&(kn<1.5)&(cosang>0.77),m,-1)
        _,mx,_,loc=cv2.minMaxLoc(m)
        du=(x0+loc[0]+half-cu)*sc; dv=(y0+loc[1]+half-cv)*sc    # mosaic px shift
        # to local metres: invert linear part of A
        L=np.linalg.inv(A[:2,:2].T); dxy=L@np.array([du,dv])/1.0
        rows.append((h,dxy[0],dxy[1],mx))
    r=np.array(rows); print(k,"matches",len(r),"strong(>0.6)",int((r[:,3]>0.6).sum()) if len(r) else 0)
    if len(r)==0: continue
    s=r[r[:,3]>0.5] if (r[:,3]>0.5).sum()>=4 else r
    kx=np.median(s[:,1]/s[:,0]); ky=np.median(s[:,2]/s[:,0])
    # robust refit by LS on inliers
    ok=np.hypot(s[:,1]-kx*s[:,0],s[:,2]-ky*s[:,0])<0.35*s[:,0]
    if ok.sum()>=3: kx=(s[ok,1]*s[ok,0]).sum()/(s[ok,0]**2).sum(); ky=(s[ok,2]*s[ok,0]).sum()/(s[ok,0]**2).sum()
    res[k]=[float(kx),float(ky)]; print("  shift per m height (kx,ky)=(%.3f,%.3f)  |k|=%.2f  inliers %d/%d"%(kx,ky,np.hypot(kx,ky),int(ok.sum()),len(s)))
json.dump(res,open(W+"ukosne/shifts.json","w"))
