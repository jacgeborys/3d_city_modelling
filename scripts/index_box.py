"""usage: index_box.py NAME LAT LON [half=350]  -> data/index_NAME.json (LiDAR + ortho index entries covering the box) + HEAD sizes. No downloads."""
import sys, json, subprocess, urllib.request, urllib.parse
from lxml import etree
from pyproj import Transformer
name=sys.argv[1]; lat=float(sys.argv[2]); lon=float(sys.argv[3]); half=float(sys.argv[4]) if len(sys.argv)>4 else 350
X,Y=Transformer.from_crs(4326,2180,always_xy=True).transform(lon,lat); print('EPSG:2180',round(X),round(Y))
b=f"{Y-half-20},{X-half-20},{Y+half+20},{X+half+20},urn:ogc:def:crs:EPSG::2180"   # N,E axis order
base="https://mapy.geoportal.gov.pl/wss/service/PZGIK/"
def q(svc,typ):
    u=base+svc+"?"+urllib.parse.urlencode(dict(service="WFS",version="2.0.0",request="GetFeature",typeNames=typ,bbox=b,count=50))
    try: t=etree.fromstring(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research-client"}),timeout=60).read())
    except Exception as e: return None,str(e)
    out=[]
    for m in t.iter():
        if etree.QName(m).localname==typ.split(":")[1]:
            d={etree.QName(c).localname:(c.text or "").strip() for c in m if len(c)==0}; out.append(d)
    return out,None
res={}
for yr in (2025,2024,2023):
    r,e=q("DanePomiaroweLidarEVRF2007/WFS/Skorowidze",f"gugik:SkorowidzDanychPomiarowychLIDAR{yr}"); print('lidar',yr,len(r) if r is not None else e)
    if r: res['lidar']=r; break
for yr in (2025,2024,2023):
    r,e=q("ORTO/WFS/Skorowidze",f"gugik:SkorowidzOrtofomapy{yr}"); print('ortho',yr,len(r) if r is not None else e)
    if r: res['ortho']=r; break
tot=0
for k in res:
    for d in res[k]:
        u=d.get('url_do_pobrania'); 
        if not u: continue
        h=subprocess.run(['curl','-sI','-L','-A','research-client',u],capture_output=True,text=True).stdout
        n=[int(l.split(':')[1]) for l in h.splitlines() if l.lower().startswith('content-length')]; d['bytes']=n[-1] if n else 0; tot+=d['bytes']
        print(k,d.get('godlo'),d.get('akt_rok'),d.get('char_przestrz') or d.get('piksel'),round(d['bytes']/1e6),'MB')
json.dump(dict(center=[X,Y],half=half,**res),open(f"D:/QGIS/flight_animation/data/index_{name}.json","w"),ensure_ascii=False,indent=1); print('TOTAL MB',round(tot/1e6))
