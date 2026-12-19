"""Prepare a 700 m box: ortho crop (5 cm + 10 cm JPEG), DTM 0.5 m, building-class max-height raster 0.5 m.
Usage: python -I prep_box.py NAME X Y "lidar_glob1;lidar_glob2" "ortho1.tif;ortho2.tif"   (X,Y = EPSG:2180 centre)"""
import sys,os,json,subprocess,numpy as np
R="D:/QGIS/flight_animation/data/"; name,X,Y=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); lid=sys.argv[4].split(";"); ort=sys.argv[5].split(";")
Q="C:/Program Files/QGIS 3.28.3/bin/"; W=R+f"work/{name}/"; os.makedirs(W,exist_ok=True); h=350
b=f"([{X-h},{X+h}],[{Y-h},{Y+h}])"
def pdal(extra,out,res,otype,limits=None):
    st=[{"type":"readers.las","filename":g} for g in lid]+[{"type":"filters.merge"}] if len(lid)>1 else [{"type":"readers.las","filename":lid[0]}]
    st+= [{"type":"filters.crop","bounds":b}]
    if limits: st.append({"type":"filters.range","limits":limits})
    st.append({"type":"writers.gdal","filename":out,"resolution":res,"output_type":otype,"dimension":"Z","window_size":extra,"gdalopts":"COMPRESS=DEFLATE","override_srs":"EPSG:2180"})
    p=W+"pipe.json"; json.dump({"pipeline":st},open(p,"w")); subprocess.run([Q+"pdal.exe","pipeline",p],check=True)
pdal(12,W+"dtm_050.tif",0.5,"mean","Classification[2:2]")
pdal(0,W+"bld_max_050.tif",0.5,"max","Classification[6:6]")
pdal(6,W+"dsm_025.tif",0.25,"max","Classification![7:7],Classification![18:18]")
subprocess.run([Q+"gdalbuildvrt.exe","-q","-allow_projection_difference","-overwrite",W+"ortho.vrt"]+ort,check=True)
subprocess.run([Q+"gdal_translate.exe","-q","-projwin",str(X-h),str(Y+h),str(X+h),str(Y-h),"-co","COMPRESS=JPEG","-co","JPEG_QUALITY=92","-co","PHOTOMETRIC=YCBCR","-co","TILED=YES","-co","BIGTIFF=IF_SAFER",W+"ortho.vrt",W+"ortho_5cm.tif"],check=True)
import rasterio
from rasterio.enums import Resampling
from PIL import Image
im=rasterio.open(W+"ortho_5cm.tif").read(out_shape=(3,7000,7000),resampling=Resampling.average); Image.fromarray(np.moveaxis(im,0,2)).save(W+"ortho_10cm.jpg",quality=93)
g=rasterio.open(W+"dtm_050.tif").read(1).astype("float32"); g[g==-9999]=np.nan
g0=float(np.nanmedian(g)); g=np.where(np.isfinite(g),g,g0); np.save(W+"dtm_1m.npy",np.flipud(g-g0)[::2,::2].astype("float32"))
json.dump(dict(X=X,Y=Y,z0=g0),open(W+"box.json","w")); print("prep done",name,"ground z0",g0)
