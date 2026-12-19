"""Estimate roof shift per metre of height (k) and direction for each oblique mosaic by template-matching roofs (vertical 2018 -> oblique 2018)."""
import cv2,json,numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
W="D:/QGIS/flight_animation/data/work/"; S=0.15; ds=2; res=S*ds          # work at 30 cm
def load(n): return cv2.resize(cv2.cvtColor(np.array(Image.open(W+n).convert("RGB")),cv2.COLOR_RGB2GRAY),None,fx=1/ds,fy=1/ds,interpolation=cv2.INTER_AREA)
V=load("vert2018.jpg"); O={d:load(f"obl2018_{d}.jpg") for d in "NESW"}
B=json.load(open(W+"buildings.json")); out={}
def px(x,y): return (x+500)/res,(500-y)/res
cand=[]
for b in B:
    h=b["roof"]-b["base"]
    if 35<h<130:
        xs=[p[0] for p in b["ext"]]; ys=[p[1] for p in b["ext"]]
        if abs(np.mean(xs))<250 and abs(np.mean(ys))<250: cand.append((h,b,min(xs),max(xs),min(ys),max(ys)))
cand.sort(key=lambda c:-(c[3]-c[2])*(c[5]-c[4])); print("candidates",len(cand))
for d in "NESW":
    rows=[]
    for h,b,x1,x2,y1,y2 in cand[:10]:
        cx,cy=(x1+x2)/2,(y1+y2)/2; w,hh=(x2-x1)*.6,(y2-y1)*.6
        if min(w,hh)<10: continue
        u1,v1=px(cx-w/2,cy+hh/2); u2,v2=px(cx+w/2,cy-hh/2); t=V[int(v1):int(v2),int(u1):int(u2)]
        m=int(h*1.4/res); su1,sv1=max(0,int(u1)-m),max(0,int(v1)-m); su2,sv2=int(u2)+m,int(v2)+m
        sea=O[d][sv1:sv2,su1:su2]
        if sea.shape[0]<=t.shape[0] or sea.shape[1]<=t.shape[1]: continue
        r=cv2.matchTemplate(sea,t,cv2.TM_CCOEFF_NORMED); _,mx,_,loc=cv2.minMaxLoc(r)
        dx=(su1+loc[0]-int(u1))*res; dy=-(sv1+loc[1]-int(v1))*res          # metres, +x east, +y north
        rows.append((round(h),round(mx,2),round(dx,1),round(dy,1)))
    print(d,rows)
    good=[r for r in rows if r[1]>0.5]
    if good:
        sh=np.array([[r[2],r[3]] for r in good]); hs=np.array([r[0] for r in good]); k=np.linalg.lstsq(hs[:,None],sh,rcond=None)[0][0]
        out[d]=dict(kx=float(k[0]),ky=float(k[1]),n=len(good)); print("  ->",d,"shift/height (x,y)=",np.round(k,3),"|k|=",round(float(np.hypot(*k)),3),"tilt~",round(float(np.degrees(np.arctan(np.hypot(*k)))),1),"deg, n=",len(good))
json.dump(out,open(W+"oblique_calib.json","w"))
