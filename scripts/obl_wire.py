# usage: obl_wire.py VIEW x0 y0 x1 y1 scale out.jpg [minheight]  : draw slice outlines (colour by height) projected with pose_VIEW.json onto photo crop
import sys, json, numpy as np, cv2
sys.path.insert(0,'D:/QGIS/flight_animation/scripts')
from obl_pose import *
v=sys.argv[1]; x0,y0,x1,y1,sc=map(int,sys.argv[2:7]); out=sys.argv[7]; minh=float(sys.argv[8]) if len(sys.argv)>8 else 0
s=json.load(open(W+f'obl2022/pose_{v}.json')); rv=np.array(s['rvec']); tv=np.array(s['tvec']); f=s['f']
ph=cv2.imread(W+f'obl2022/{v}.jpeg')[y0:y1,x0:x1]; ph=cv2.resize(ph,None,fx=1/sc,fy=1/sc,interpolation=cv2.INTER_AREA)
sl=json.load(open(W+'onz/slices.json'))['slices']
def col(z): return (int(255*min(z/200,1)),int(255*(1-min(z/200,1))),255) if False else ((0,255,255) if z<30 else (0,165,255) if z<80 else (0,0,255) if z<130 else (255,0,255))
for k,sli in enumerate(sl):
    if sli['z1']<minh: continue
    if k%6!=0 and sli is not sl[-1]: continue
    for p in sli['polys']:
        P=np.array([[x,y,sli['z1']] for x,y in p['ext']],float); uv=project(P,rv,tv,f)
        uv=(uv-[x0,y0])/sc
        cv2.polylines(ph,[uv.astype(np.int32)],True,col(sli['z1']),1)
cv2.imwrite(out,ph)
