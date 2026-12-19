"""Estimate crowns from local class 5 returns. One pixel per metre, north up."""
import json
import os,sys
from pathlib import Path
qgis_dll=os.add_dll_directory(str(Path(sys.executable).parents[2]/'bin'))
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd

root=Path(__file__).resolve().parents[1]
d=root/'output/diagnostics'
m=json.loads((d/'Warsaw_day_manifest.json').read_text())
v=np.load(d/'Warsaw_day_canopy.npy')
w,s,e,n=m['bounds']
assert v.shape==(n-s,e-w)
mask=Image.new('L',(e-w,n-s))
draw=ImageDraw.Draw(mask)
def ring(points,fill):
    draw.polygon([(x-w,n-y) for x,y in points],fill=fill)
for fid,floors,parts,*other in m['buildings']:
    for rings in parts:
        for i,r in enumerate(rings):
            ring(r,int(i==0))
slices=json.loads((root/'data/work/onz/slices.json').read_text())['slices']
for poly in min(slices,key=lambda r:abs(r['z0']-7))['polys']:
    ring(poly['ext'],1)
    for hole in poly['holes']:
        ring(hole,0)
clear=nd.distance_transform_edt(np.asarray(mask)==0)
ground=nd.zoom(np.asarray(m['terrain'],dtype='f')[::-1],
               [v.shape[i]/np.shape(m['terrain'])[i] for i in (0,1)],order=1)
height=v-ground
valid=(height>3.7)&(height<29)&(clear>1)
cover=nd.uniform_filter(valid.astype('f'),5)
canopy=nd.gaussian_filter(np.where(valid,height,0),1.15)
rgb=np.asarray(Image.open(d/m['photo']).convert('RGB').resize(mask.size))
peaks=(canopy==nd.maximum_filter(canopy,7))&(cover>.43)&(clear>2)&valid
ys,xs=np.where(peaks)
records=[]
occupied=np.zeros_like(valid)
for idx in np.argsort(-canopy[ys,xs]):
    i,j=int(ys[idx]),int(xs[idx])
    x,y=j+w+.5,n-i-.5
    if occupied[i,j] or not (-270<x<690 and -415<y<708):
        continue
    region=np.s_[i-3:i+4,j-3:j+4]
    color=rgb[region].mean((0,1))/255
    if color[1]<color[0]*.91 or color[1]<color[2]*.94:
        continue
    h=float(np.percentile(height[region][valid[region]],90))
    radius=min(clear[i,j]*.93,6.7,h*.37,2+4.4*float(cover[i,j]))
    if radius<1.6:
        continue
    records.append(dict(x=x,y=y,zg=round(float(ground[i,j])-.25,2),
                        h=round(h,2),r=round(radius,2),rgb=color.round(3).tolist()))
    k=int(radius*1.22)
    offsets=np.arange(-k,k+1)**2
    occupied[i-k:i+k+1,j-k:j+k+1]|=offsets[:,None]+offsets<=k*k
print(len(records),'estimated crowns')
m['trees']='Warsaw_day_trees.json'
for name,value in [(m['trees'],records),('Warsaw_day_green_manifest.json',m)]:
    with (d/name).open('x') as out:
        json.dump(value,out,separators=(',',':'))
