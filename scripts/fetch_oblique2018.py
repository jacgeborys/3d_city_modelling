"""Fetch 2018 oblique (N/E/S/W) + vertical fotoplan from the official Warsaw WMS for a 1 km box, 15 cm/px, in 250 m tiles; mosaic to data/work."""
import requests,time,io,os
from PIL import Image
R="D:/QGIS/flight_animation/"; x0,y0=635477,486738; half=500; ts=250; px=1667   # 250 m / 1667 px = 15 cm
H={"User-Agent":"research-client"}; N=int(2*half/ts)
for L,name in [("RASTER_FOTOPLAN_2018_N","N"),("RASTER_FOTOPLAN_2018_E","E"),("RASTER_FOTOPLAN_2018_S","S"),("RASTER_FOTOPLAN_2018_W","W"),("RASTER_FOTOPLAN_2018","vert")]:
    mos=Image.new("RGB",(N*px,N*px)); t0=time.time()
    for i in range(N):
        for j in range(N):
            xa=x0-half+i*ts; yb=y0+half-j*ts; f=f"{R}data/raw/oblique_2018_wms/{name}_{i}_{j}.jpg"
            if not os.path.exists(f):
                for k in range(3):
                    r=requests.get("https://wms.um.warszawa.pl/serwis",params=dict(SERVICE="WMS",VERSION="1.1.1",REQUEST="GetMap",LAYERS=L,STYLES="",SRS="EPSG:2180",BBOX=f"{xa},{yb-ts},{xa+ts},{yb}",WIDTH=px,HEIGHT=px,FORMAT="image/jpeg"),headers=H,timeout=120)
                    if r.headers.get("content-type","").startswith("image"): open(f,"wb").write(r.content); break
                    time.sleep(2)
                else: raise SystemExit("failed "+f+" "+r.text[:100])
                time.sleep(0.3)
            mos.paste(Image.open(f).convert("RGB"),(i*px,j*px))
    mos.save(f"{R}data/work/obl2018_{name}.jpg" if name!="vert" else f"{R}data/work/vert2018.jpg",quality=92); print(name,"done",round(time.time()-t0),"s",flush=True)
