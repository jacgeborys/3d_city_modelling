# usage: obl_sift.py VIEW [iterations]   Refine pose by SIFT matching photo <-> ortho warped with current pose, then PnP-RANSAC (ground pts, DTM z).
import sys, json, numpy as np, cv2
sys.path.insert(0,'D:/QGIS/flight_animation/scripts')
from obl_pose import *
v=sys.argv[1]; iters=int(sys.argv[2]) if len(sys.argv)>2 else 2
DS=3  # photo downsample
ph_full=cv2.imread(W+f'obl2022/{v}.jpeg'); ph=cv2.resize(ph_full,None,fx=1/DS,fy=1/DS,interpolation=cv2.INTER_AREA); del ph_full
ort=cv2.imread(W+'onz/ortho_10cm.jpg'); Ho,Wo=ort.shape[:2]
Ho2w=np.array([[0.1,0,-Wo/20],[0,-0.1,Ho/20],[0,0,1]])
gray=lambda im: cv2.createCLAHE(3.0,(8,8)).apply(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY))
sift=cv2.SIFT_create(nfeatures=20000,contrastThreshold=0.02)
s=json.load(open(W+f'obl2022/pose_{v}.json'))
for it in range(iters):
    R=cv2.Rodrigues(np.array(s['rvec']))[0]; t=np.array(s['tvec']); f=s['f']
    Hw2i=K(f)@np.column_stack([R[:,0],R[:,1],t]); Ho2i=Hw2i@Ho2w
    S=np.diag([1/DS,1/DS,1.]); M=S@Ho2i
    warp=cv2.warpPerspective(ort,M,(ph.shape[1],ph.shape[0]),flags=cv2.INTER_LINEAR)
    mask=(warp.sum(2)>0).astype(np.uint8)*255
    k1,d1=sift.detectAndCompute(gray(ph),None); k2,d2=sift.detectAndCompute(gray(warp),mask)
    m=cv2.BFMatcher().knnMatch(d1,d2,k=2); good=[a for a,b in m if a.distance<0.8*b.distance]
    p1=np.float32([k1[a.queryIdx].pt for a in good]); p2=np.float32([k2[a.trainIdx].pt for a in good])
    Hh,inl=cv2.findHomography(p2,p1,cv2.RANSAC,6.0)   # warp->photo residual homography (ground plane)
    inl=inl.ravel().astype(bool); print(f'iter {it}: kp {len(k1)}/{len(k2)} matches {len(good)} inliers {inl.sum()}')
    # inlier correspondences -> ortho px -> world xy ; photo uv full-res
    pw=cv2.perspectiveTransform(p2[inl].reshape(-1,1,2),np.linalg.inv(M)).reshape(-1,2)   # ortho px
    wxy=(Ho2w@np.column_stack([pw,np.ones(len(pw))]).T).T; wxy=wxy[:,:2]
    uv=p1[inl]*DS
    z=gz(wxy[:,0],wxy[:,1]); P=np.column_stack([wxy,z])
    # robust PnP refine (free f) starting from current pose
    def res(x): return (project(P,x[:3],x[3:6],x[6])-uv).ravel()
    x0=np.r_[s['rvec'],s['tvec'],f]
    r=least_squares(res,x0,x_scale=np.r_[[0.01]*3,[10]*3,1000],loss='soft_l1',f_scale=8)
    e=np.linalg.norm(res(r.x).reshape(-1,2),axis=1); keep=e<12
    r=least_squares(lambda x:(project(P[keep],x[:3],x[3:6],x[6])-uv[keep]).ravel(),r.x,x_scale=np.r_[[0.01]*3,[10]*3,1000],loss='soft_l1',f_scale=5)
    e2=np.linalg.norm((project(P[keep],r.x[:3],r.x[3:6],r.x[6])-uv[keep]),axis=1)
    Rr=cv2.Rodrigues(r.x[:3])[0]; C=-Rr.T@r.x[3:6]
    print(f'  kept {keep.sum()} median err {np.median(e2):.1f}px f={r.x[6]:.0f} C={np.round(C,0)}')
    s=dict(rvec=r.x[:3].tolist(),tvec=r.x[3:6].tolist(),f=float(r.x[6]),C=C.tolist(),n=int(keep.sum()))
json.dump(s,open(W+f'obl2022/pose_{v}.json','w'))
