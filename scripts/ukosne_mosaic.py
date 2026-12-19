"""usage: ukosne_mosaic.py NAME -> data/work/NAME/ukosne/<set>.jpg (stitched) + affine.json (local metres -> mosaic px, shared by sets)"""
import sys, json, math, numpy as np, cv2, os
from pyproj import Transformer
name=sys.argv[1]; R="D:/QGIS/flight_animation/data/"; t=json.load(open(R+f"work/{name}/tiles.json")); b=json.load(open(R+f"work/{name}/box.json"))
x0,x1,y0,y1=t["x0"],t["x1"],t["y0"],t["y1"]; W=(x1-x0+1)*256; H=(y1-y0+1)*256; os.makedirs(R+f"work/{name}/ukosne",exist_ok=True)
for k in "NESWO":
    M=np.zeros((H,W,3),np.uint8); bad=0
    for x in range(x0,x1+1):
        for y in range(y0,y1+1):
            im=cv2.imread(R+f"raw/ukosne_tiles/{name}_{k}/{x}_{y}.jpg")
            if im is None or im.shape[:2]!=(256,256): bad+=1; continue
            M[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]=im
    cv2.imwrite(R+f"work/{name}/ukosne/{k}.jpg",M,[cv2.IMWRITE_JPEG_QUALITY,95]); print(k,"missing/bad tiles",bad,"of",(x1-x0+1)*(y1-y0+1),"black %",round(100*(M.sum(2)==0).mean(),1))
tr=Transformer.from_crs(2180,4326,always_xy=True); pts=[];px=[]
for lx in np.linspace(-120,120,5):
    for ly in np.linspace(-120,120,5):
        lon,lat=tr.transform(b["X"]+lx,b["Y"]+ly); n=2**21
        u=((lon+180)/360*n-x0)*256; v=((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n-y0)*256; pts.append([lx,ly,1]); px.append([u,v])
A,res,_,_=np.linalg.lstsq(np.array(pts),np.array(px),rcond=None)   # 3x2: [u v] = [x y 1] @ A
err=np.abs(np.array(pts)@A-np.array(px)).max(); print("affine max err px",round(err,3),"scale px/m",round(math.hypot(A[0,0],A[0,1]),3))
json.dump(dict(A=A.tolist(),W=W,H=H),open(R+f"work/{name}/ukosne/affine.json","w"))
