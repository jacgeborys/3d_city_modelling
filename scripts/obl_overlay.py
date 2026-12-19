# usage: obl_overlay.py VIEW x0 y0 x1 y1 scale out.jpg  : photo crop blended 50/50 with ortho warped via ground plane (z=0) of the fitted pose
import sys, json, numpy as np, cv2
sys.path.insert(0,'D:/QGIS/flight_animation/scripts')
from obl_pose import *
v=sys.argv[1]; x0,y0,x1,y1,sc=map(int,sys.argv[2:7]); out=sys.argv[7]
s=json.load(open(W+f'obl2022/pose_{v}.json')); R=cv2.Rodrigues(np.array(s['rvec']))[0]; t=np.array(s['tvec']); Km=K(s['f'])
ph=cv2.imread(W+f'obl2022/{v}.jpeg')[y0:y1,x0:x1]; ph=cv2.resize(ph,None,fx=1/sc,fy=1/sc,interpolation=cv2.INTER_AREA)
ort=cv2.imread(W+'onz/ortho_10cm.jpg'); Ho,Wo=ort.shape[:2]
# ortho pixel (u,v) -> world (x,y)=((u-Wo/2)/10,(Ho/2-v)/10), z=0.  world->image: Km[R|t]; build image->ortho homography
Hw2i=Km@np.stack([R[:,0],R[:,1],t]).T if False else Km@np.column_stack([R[:,0],R[:,1],t])
Ho2w=np.array([[0.1,0,-Wo/20],[0,-0.1,Ho/20],[0,0,1]])
Ho2i=Hw2i@Ho2w   # ortho px -> image px
S=np.array([[1/sc,0,-x0/sc],[0,1/sc,-y0/sc],[0,0,1]])
warp=cv2.warpPerspective(ort,S@Ho2i,(ph.shape[1],ph.shape[0]),flags=cv2.INTER_AREA)
bl=cv2.addWeighted(ph,0.5,warp,0.5,0)
def grid(im):
    st=200
    for X in range((x0//st+1)*st,x1,st):
        p=(X-x0)//sc; cv2.line(im,(p,0),(p,im.shape[0]),(0,255,255),1); cv2.putText(im,str(X),(p+2,12),0,0.45,(0,255,255),1)
    for Y in range((y0//st+1)*st,y1,st):
        p=(Y-y0)//sc; cv2.line(im,(0,p),(im.shape[1],p),(0,255,255),1); cv2.putText(im,str(Y),(2,p-2),0,0.45,(0,255,255),1)
    return im
if len(sys.argv)<9: cv2.imwrite(out,bl)
else:
    cv2.imwrite(out.replace('.jpg','_photo.jpg'),grid(ph.copy())); cv2.imwrite(out.replace('.jpg','_warp.jpg'),grid(warp.copy()))
