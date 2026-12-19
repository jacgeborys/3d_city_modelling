# usage: obl_ground_h.py VIEW px0 py0 px1 py1  wx0 wy0 wx1 wy1 [out_prefix]
# SIFT+RANSAC homography between a photo window and an ortho window (local metres), ground plane. Prints inliers, saves H (world m -> photo px).
import sys, json, numpy as np, cv2
W='D:/QGIS/flight_animation/data/work/'
v=sys.argv[1]; px0,py0,px1,py1=map(int,sys.argv[2:6]); wx0,wy0,wx1,wy1=map(float,sys.argv[6:10]); pre=sys.argv[10] if len(sys.argv)>10 else 'gh'
ph=cv2.imread(W+f'obl2022/{v}.jpeg')[py0:py1,px0:px1]; sp=2; ph=cv2.resize(ph,None,fx=1/sp,fy=1/sp,interpolation=cv2.INTER_AREA)
ort=cv2.imread(W+'onz/ortho_10cm.jpg'); Ho,Wo=ort.shape[:2]
ox0,ox1=int(Wo/2+wx0*10),int(Wo/2+wx1*10); oy0,oy1=int(Ho/2-wy1*10),int(Ho/2-wy0*10)
oc=ort[oy0:oy1,ox0:ox1]; so=4; oc=cv2.resize(oc,None,fx=1/so,fy=1/so,interpolation=cv2.INTER_AREA)   # 0.4 m/px
cl=cv2.createCLAHE(3.0,(8,8)); g=lambda im: cl.apply(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY))
sift=cv2.SIFT_create(nfeatures=30000,contrastThreshold=0.01)
best=None
# photo is rotated/foreshortened vs ortho: try 4 ortho rotations (0/90/180/270) and a few vertical squashes of the photo
for rot in range(4):
    o=np.rot90(oc,rot).copy()
    k2,d2=sift.detectAndCompute(g(o),None)
    for sq in (1.0,0.7,0.5):
        p=cv2.resize(ph,None,fx=1.0,fy=sq); k1,d1=sift.detectAndCompute(g(p),None)
        m=cv2.BFMatcher().knnMatch(d1,d2,k=2); good=[a for a,b in m if a.distance<0.8*b.distance]
        if len(good)<8: continue
        a=np.float32([k1[x.queryIdx].pt for x in good]); b=np.float32([k2[x.trainIdx].pt for x in good])
        H,inl=cv2.findHomography(b,a,cv2.RANSAC,8.0)
        if H is None: continue
        n=int(inl.sum()); print('rot',rot,'squash',sq,'matches',len(good),'inliers',n)
        if best is None or n>best[0]: best=(n,rot,sq,H,a,b,inl)
if best is None: print('no solution'); sys.exit()
n,rot,sq,H,a,b,inl=best; print('BEST inliers',n,'rot',rot,'squash',sq)
# compose: world metres -> photo full-res px
h,w=oc.shape[:2]
def to_rot(pt):   # ortho-small coords before rotation -> after np.rot90(k=rot) coords
    x,y=pt
    for _ in range(rot): x,y=y,(w-1)-x if False else (y,(w-1)-x)
    return x,y
# simpler: build matrices explicitly
R=np.eye(3)
for _ in range(rot): R=np.array([[0,1,0],[-1,0,w-1],[0,0,1]])@R if False else np.array([[0,1,0],[-1,0,w-1],[0,0,1]])@R
# note: np.rot90 counter-clockwise: (x,y)->(y, w-1-x) for first rotation, w updates; handle square/non-square via sequence
Rm=np.eye(3); ww,hh=w,h
for _ in range(rot):
    Rm=np.array([[0,1,0],[-1,0,ww-1],[0,0,1]])@Rm; ww,hh=hh,ww
# world metre -> ortho-small px
Wm=np.array([[10/so,0,-(wx0*10)/so],[0,-10/so,(wy1*10)/so],[0,0,1]])
S=np.diag([1,sq,1.0]); Hf=np.array([[sp,0,px0],[0,sp,py0],[0,0,1]])@np.linalg.inv(S)@H@Rm@Wm
json.dump(dict(H=Hf.tolist(),inliers=n),open(W+f'obl2022/{pre}_{v}.json','w'))
# check: ortho pixel of known local points -> photo px
for P in [(275,105),(265,112),(280,95)]:
    q=Hf@[P[0],P[1],1]; print('world',P,'-> photo',np.round(q[:2]/q[2]))
