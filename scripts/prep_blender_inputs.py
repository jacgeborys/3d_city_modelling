"""DSM 0.25 m -> 0.5 m max-pooled grid (nodata filled from DTM) and ortho 5 cm -> 10 cm JPEG for Blender."""
import numpy as np, rasterio
from rasterio.enums import Resampling
from PIL import Image
W="D:/QGIS/flight_animation/data/work/"
with rasterio.open(W+"dsm_025.tif") as d: z=d.read(1).astype("float32"); nd=d.nodata
with rasterio.open(W+"dtm_050.tif") as d: g=d.read(1,out_shape=(2801,2801),resampling=Resampling.nearest).astype("float32")
bad=(z==nd)|~np.isfinite(z); print("dsm nodata %",round(bad.mean()*100,2))
gb=(g==-9999)|~np.isfinite(g); g=np.where(gb,np.nanmedian(g[~gb]),g)
z=np.where(bad,g,z)
n=2800; z=z[:n,:n].reshape(1400,2,1400,2).max(axis=(1,3))     # rows top=north
z=np.flipud(z)                                               # rows now south->north (y increasing)
np.save(W+"dsm_05.npy",(z-104.0).astype("float32")); print("dsm_05",z.shape,z.min(),z.max())
with rasterio.open(W+"ortho_5cm.tif") as d: im=d.read(out_shape=(3,7000,7000),resampling=Resampling.average)
Image.fromarray(np.moveaxis(im,0,2)).save(W+"ortho_10cm.jpg",quality=93); print("ortho saved")
