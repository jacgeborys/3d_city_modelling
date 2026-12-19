"""usage: make_trees.py NAME "lidar_glob" X Y -> data/work/NAME/trees.json [{x,y,z,h,r,rgb}] (local coords; z = crown base ground, h = crown top above ground)"""
import sys, json, subprocess, numpy as np, rasterio, cv2
from scipy import ndimage as ndi
name=sys.argv[1]; lid=sys.argv[2]; X=int(sys.argv[3]); Y=int(sys.argv[4]); R="D:/QGIS/flight_animation/data/"; W=R+f"work/{name}/"; h=350
Q="C:/Program Files/QGIS 3.28.3/bin/pdal.exe"
st=[{"type":"readers.las","filename":lid},{"type":"filters.crop","bounds":f"([{X-h},{X+h}],[{Y-h},{Y+h}])"},{"type":"filters.range","limits":"Classification[4:5]"},
    {"type":"writers.gdal","filename":W+"veg_max_050.tif","resolution":0.5,"output_type":"max","dimension":"Z","window_size":0,"gdalopts":"COMPRESS=DEFLATE","override_srs":"EPSG:2180"}]
json.dump({"pipeline":st},open(W+"pipe_veg.json","w")); subprocess.run([Q,"pipeline",W+"pipe_veg.json"],check=True)
v=rasterio.open(W+"veg_max_050.tif"); a=v.read(1).astype("float32"); a[a==-9999]=np.nan; tr=v.transform
dt=rasterio.open(W+"dtm_050.tif"); d=dt.read(1).astype("float32"); d[d==-9999]=np.nan
# align dtm to veg grid by pixel offset
r0,c0=map(int,(~dt.transform*(tr*(0,0)))[::-1]); 
d2=np.full(a.shape,np.nan,np.float32); rr=min(a.shape[0],d.shape[0]-r0); cc=min(a.shape[1],d.shape[1]-c0); d2[:rr,:cc]=d[r0:r0+rr,c0:c0+cc]
d2=np.where(np.isfinite(d2),d2,np.nanmedian(d2))
chm=np.where(np.isfinite(a),a-d2,0).clip(0,40); chm=ndi.gaussian_filter(chm,2.0)      # 1 m smoothing (sigma 2 px)
pk=(chm==ndi.maximum_filter(chm,size=9))&(chm>=3.0)
ys,xs=np.nonzero(pk); out=[]; z0=json.load(open(W+"box.json"))["z0"]
ort=cv2.imread(W+"ortho_10cm.jpg")
for r,c in zip(ys,xs):
    H0=float(chm[r,c]); 
    # radius: walk 8 directions until chm < 0.45*H0
    rs=[]
    for ang in np.arange(0,2*np.pi,np.pi/4):
        k=0
        while k<14*2:
            rr_,cc_=int(round(r+np.sin(ang)*k)),int(round(c+np.cos(ang)*k))
            if not(0<=rr_<chm.shape[0] and 0<=cc_<chm.shape[1]) or chm[rr_,cc_]<0.62*H0: break
            k+=1
        rs.append(k*0.5)
    rad=float(np.clip(np.mean(rs)+0.3,1.5,5.5))
    xx,yy=tr*(c+0.5,r+0.5); lx,ly=xx-X,yy-Y
    if abs(lx)>h or abs(ly)>h: continue
    px,py=int(3500+lx*10),int(3500-ly*10); patch=ort[max(py-8,0):py+8,max(px-8,0):px+8].reshape(-1,3).mean(0)[::-1]/255.0
    out.append(dict(x=round(float(lx),2),y=round(float(ly),2),zg=round(float(d2[r,c]-z0),2),h=round(H0,1),r=round(rad,1),rgb=[round(float(q),3) for q in patch]))
json.dump(out,open(W+"trees.json","w")); hs=np.array([t["h"] for t in out]); print("trees",len(out),"height median %.1f max %.1f"%(np.median(hs),hs.max()),"radius median %.1f"%np.median([t["r"] for t in out]))
