"""usage: facade_shear.py NAME -> data/work/NAME/ukosne/shear.json : per wall segment, along-wall shift correction (m per m height) that makes window edges vertical."""
import sys, json, numpy as np, cv2
name=sys.argv[1]; SLN=sys.argv[2] if len(sys.argv)>2 else "slices"; R="D:/QGIS/flight_animation/data/"; W=R+f"work/{name}/"
SH=json.load(open(W+"ukosne/shifts.json")); AF=json.load(open(W+"ukosne/affine.json")); A=np.array(AF["A"]); MW,MH=AF["W"],AF["H"]; names=[k for k in "NESW" if k in SH]
g=np.load(W+"dtm_1m.npy"); n=g.shape[0]; h=350.0
def ground(x,y):
    fx=np.clip((x+h)/(2*h)*(n-1),0,n-1.001); fy=np.clip((y+h)/(2*h)*(n-1),0,n-1.001); i0=int(fy); j0=int(fx); ty=fy-i0; tx=fx-j0
    return g[i0,j0]*(1-ty)*(1-tx)+g[i0+1,j0]*ty*(1-tx)+g[i0,j0+1]*(1-ty)*tx+g[i0+1,j0+1]*ty*tx
gray={k:cv2.cvtColor(cv2.imread(W+f"ukosne/{k}.jpg"),cv2.COLOR_BGR2GRAY) for k in names}
walls={}
def sa(r): r=np.array(r); return 0.5*np.sum(r[:,0]*np.roll(r[:,1],-1)-np.roll(r[:,0],-1)*r[:,1])
for S in json.load(open(W+SLN+".json"))["slices"]:
    for P in S["polys"]:
        for ring,hole in [(P["ext"],False)]+[(hh,True) for hh in P["holes"]]:
            ccw=sa(ring)>0; out=ccw if not hole else (not ccw)   # outward normal on right of edge if (ring is CCW & ext) or (CW & hole)
            for i in range(len(ring)):
                (x1,y1),(x2,y2)=ring[i],ring[(i+1)%len(ring)]
                L=((x2-x1)**2+(y2-y1)**2)**.5
                if L<4: continue
                nx,ny=((y2-y1)/L,-(x2-x1)/L) if out else (-(y2-y1)/L,(x2-x1)/L)
                key=tuple(sorted([(round(x1,1),round(y1,1)),(round(x2,1),round(y2,1))])); w=walls.setdefault(key,dict(p=((x1,y1),(x2,y2)),n=(nx,ny),z0=S["z0"],z1=S["z1"]))
                w["z0"]=min(w["z0"],S["z0"]); w["z1"]=max(w["z1"],S["z1"])
res={}; stats=[]
for key,w in walls.items():
    (x1,y1),(x2,y2)=w["p"]; L=((x2-x1)**2+(y2-y1)**2)**.5; nx,ny=w["n"]
    best=None; bd=0.3
    for k in names:
        sx,sy=SH[k]; d=-(nx*sx+ny*sy)/(sx*sx+sy*sy)**.5
        if d>bd: bd=d; best=k
    if best is None: continue
    zb=ground((x1+x2)/2,(y1+y2)/2); top=min(w["z1"]-zb,32.0)
    if top<6: continue
    dx,dy=(x2-x1)/L,(y2-y1)/L; sx,sy=SH[best]
    ts=np.arange(0,L,0.1); zs=np.arange(0.5,top,0.1)                       # keep above ground clutter
    T,Z=np.meshgrid(ts,zs); X=x1+dx*T; Y=y1+dy*T; sc={}
    for dl in np.arange(-0.5,0.501,0.05):
        ssx=sx+dl*dx; ssy=sy+dl*dy
        U=A[0,0]*(X+ssx*Z)+A[1,0]*(Y+ssy*Z)+A[2,0]; V=A[0,1]*(X+ssx*Z)+A[1,1]*(Y+ssy*Z)+A[2,1]
        if U.min()<0 or V.min()<0 or U.max()>=MW or V.max()>=MH: sc=None; break
        im=cv2.remap(gray[best],U.astype(np.float32),V.astype(np.float32),cv2.INTER_LINEAR).astype(np.float32); im=cv2.GaussianBlur(im,(0,0),1.0)
        gx=np.abs(cv2.Sobel(im,cv2.CV_32F,1,0,ksize=3)); prof=gx.mean(0); sc[round(float(dl),2)]=float(prof.var()/(prof.mean()**2+1e-6))
    if not sc: continue
    ks=sorted(sc); v=np.array([sc[q] for q in ks]); vs=np.convolve(v,np.ones(3)/3,mode="same"); i=int(np.argmax(vs[1:-1]))+1
    gain=vs[i]/max(vs[ks.index(0.0)],1e-6)
    d0=ks[i] if gain>1.12 else 0.0
    res["%.1f,%.1f,%.1f,%.1f"%(key[0][0],key[0][1],key[1][0],key[1][1])]=dict(dl=d0,set=best,d=[float(dx),float(dy)]); stats.append((d0,gain,best))
json.dump(res,open(W+("ukosne/shear.json" if SLN=="slices" else "ukosne/shear_"+SLN.split("_")[-1]+".json"),"w")); s=np.array([x[0] for x in stats]); print("walls analysed",len(stats),"corrected",int((s!=0).sum()))
for k in names:
    v=np.array([x[0] for x in stats if x[2]==k]); 
    if len(v): print(k,"n",len(v),"median dl %.2f"%np.median(v),"mean|dl| %.2f"%np.abs(v).mean())
