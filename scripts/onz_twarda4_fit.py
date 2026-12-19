"""Offline Twarda 4 registration. Separate location and datasets from SKYSAWA."""
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from onz_tower_fit import plane, CACHE, D

# z21 tile rectangles and measured corners on the upright 1:5 contact sheet.
# Each quad spans the office/residential glass up to the penthouse soffit.
TILES = {
    "west": ("E",(1170915,690481,21,12),(650,0),[(65,241),(244,184),(278,757),(111,813)]),
    "south":("N",(1170914,690469,12,22),(705,450),[(130,302),(236,269),(196,783),(101,811)]),
    "east": ("W",(1170900,690481,23,12),(660,945),[(85,244),(261,183),(264,688),(99,744)]),
    "north":("S",(1170914,690483,13,22),(885,0),[(173,347),(281,310),(308,837),(205,870)])
}


def survey():
    anchor=np.array([224.43,248.82])
    cloud=np.loadtxt(D/"Twarda4_2025.csv",delimiter=",",skiprows=1)-[636409,487105,113.96136474609375]
    shaft=cloud[(cloud[:,2]>35)&(cloud[:,2]<150)]
    walls={k:plane(shaft,a,b) for k,a,b in [
        ("west",(210.3,287.3),(224.4,248.9)),
        ("south",(224.4,248.9),(246.5,257.2)),
        ("north",(232.5,295.3),(210.3,286.3))]}
    assert all(w["median"]<.07 for w in walls.values())
    # Regularize to the two perpendicular axes about the SW corner.
    def axis(k):
        a,b=walls[k]["a"],walls[k]["b"]
        return np.subtract(b,a)/np.linalg.norm(np.subtract(b,a))
    direction=axis("south")-axis("north")+np.array([-axis("west")[1],axis("west")[0]])
    direction/=np.linalg.norm(direction)
    other=np.array([-direction[1],direction[0]])
    origin=np.linalg.solve([direction,other],[direction@walls["west"]["a"],other@walls["south"]["a"]])
    assert np.linalg.norm(origin-anchor)<.25
    u,v=((cloud[:,:2]-origin)@np.column_stack((direction,other))).T
    z=cloud[:,2]
    depth=float(other@(np.array(walls["north"]["a"])-origin))
    roof=(z>152)&(z<161)&(v>0)&(v<40)
    width=float(np.median(u[roof&(u>23.65)&(u<24.15)]))
    assert 23.65<width<24.2 and 39.7<depth<40.3
    # Return period from the exposed spandrels. The lower 19.25 m
    # survey deck is independent of the height of the first glass sill.
    use=(z>29)&(z<144)&(abs(v)<.25)&(u>0)&(u<width)
    trial=np.arange(3.21,3.54,.001)
    power=np.abs(np.exp(2j*np.pi*z[use,None]/trial).mean(axis=0))
    pitch=float(trial[power.argmax()])
    assert abs(pitch-3.35)<.012 and power.max()>.72
    phase=float(np.angle(np.exp(2j*np.pi*z[use]/pitch).mean())*pitch/(2*np.pi))
    bays=[]
    for center in (15,21,29,35):
        mask=(u<-.43)&(u>-.97)&(abs(v-center)<2.6)&(z>26)&(z<149)
        bays.append(dict(center=float(np.median(v[mask])),projection=float(-np.median(u[mask])),
                    samples=int(mask.sum())))
    assert min(q["samples"] for q in bays)>60
    # The louver stack on both short sides has a finer rhythm than the floors.
    blades=[]
    for level in np.arange(145.7,159.6,1.15):
        ok=(abs(z-level)<.19)&((abs(v-depth)<.25)|(abs(v)<.25))
        if ok.sum()>=12:
            blades.append(float(np.median(z[ok])))
    return dict(walls=walls,origin=origin.tolist(),axis=direction.tolist(),depth=depth,width=width,
                floor_pitch=pitch,spandrel0=6*pitch+phase,period_support=int(use.sum()),
                coherence=float(power.max()),west_bays=bays,blades=blades,
                roof_peak=float(z.max()),photos=TILES,
                source="Twarda4_2025.csv class 6 local survey. Warsaw 2022 z21 oblique manual quads.",
                limitations="East glazing follows upper roof returns. Horizontal window subdivision, canopy, blinds, penthouse screens and machinery are inferred.")


def rectify(side,spec):
    k,(x,y,w,h),offset,quad=spec
    # Crop offsets are native pixels. Only the picked vertices are at 1:5.
    corners=np.float32(quad)*5+np.float32(offset)
    def raw(i,j):
        return next((p for p in (CACHE/d/f"{x+i}_{y+j}.jpg" for d in
                    [f"onz_z21_{k}",f"u2022_pop_{k}_wymaskowane"]) if p.is_file()),None)
    view=Image.new("RGB",(w*256,h*256))
    for i in range(w):
        for j in range(h):
            tile=raw(i,j)
            if tile is None:
                raise FileNotFoundError((k,x+i,y+j))
            with Image.open(tile) as im:
                view.paste(im,(i*256,j*256))
    rotated=np.rot90(np.asarray(view),"NESW".index(k)).copy()
    assert (corners>=0).all() and (corners<rotated.shape[1::-1]).all()
    width=920 if side in ("east","west") else 552
    height=2738
    target=np.float32([(0,0),(width-1,0),(width-1,height-1),(0,height-1)])
    reg=cv2.getPerspectiveTransform(corners,target)
    photo=cv2.warpPerspective(rotated,reg,(width,height),flags=cv2.INTER_CUBIC)
    # The photos supply variation behind the glass. Reflections are traced in Cycles.
    rgb=photo.astype(np.float32)
    y=rgb.mean(axis=2)
    slow=cv2.GaussianBlur(y,(0,0),29)
    lum=69+23*np.log((slow+15)/(np.median(y)+15))+73*(y-slow)/(slow+22)
    result=lum[:,:,None]*[.745,.954,1.10]+(rgb-y[:,:,None])*.45
    if np.std(lum)<4 or np.mean(y==0)>.03:
        raise ValueError(f"{side}: insufficient photo detail")
    with (D/f"Twarda4_{side}_office.png").open("xb") as f:
        Image.fromarray(np.uint8(np.clip(result,9,208))).save(f,format="PNG")


if __name__=="__main__":
    data=survey()
    for side,spec in TILES.items():
        rectify(side,spec)
    with (D/"Twarda4_office_fit.json").open("x") as f:
        json.dump(data,f,indent=2)
    print("Tower %.2f x %.2f, pitch %.3f, first slab %.3f, %d louver levels, four registered references"%
          (data["width"],data["depth"],data["floor_pitch"],data["spandrel0"],len(data["blades"])))
