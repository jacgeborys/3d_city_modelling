"""Offline roof/shaft fits and manually registered z21 office colour references."""
from pathlib import Path
import json
import cv2
import numpy as np
from PIL import Image
from scipy.optimize import least_squares
from onz_q22_refs import CACHE, D

def plane(p,a,b):
    v=np.subtract(b,a)
    length=np.linalg.norm(v)
    t=v/length
    n=np.array([t[1],-t[0]])
    delta=p[:,:2]-a
    u=delta@t
    d=delta@n
    slope=intercept=0
    for limit in [1.5,.65,.38,.27,.25]:
        ok=(u>0)&(u<length)&(abs(d-slope*u-intercept)<limit)
        assert ok.sum()>400
        slope,intercept=np.polyfit(u[ok],d[ok],1)
    err=abs(d-slope*u-intercept)[ok]
    return dict(a=(a+n*intercept).tolist(), b=(b+n*(intercept+slope*length)).tolist(),
                n=int(ok.sum()),median=float(np.median(err)))


def cylinder(p,low,high):
    points=p[(p[:,2]>low)&(p[:,2]<high),:2]
    def errors(c):
        return np.linalg.norm(points-c[:2],axis=1)-c[2]
    fit=np.array((81.,192.,16.7))
    for tol in (1.5,1.1,.7,.5,.5,.5,.5):
        ok=np.abs(errors(fit))<tol
        fit=least_squares(lambda v:errors(v)[ok],fit,loss="soft_l1",f_scale=.1).x
    return dict(center=fit[:2].tolist(),radius=float(fit[2]),n=int(ok.sum()),
                median=float(np.median(abs(errors(fit)[ok]))))


def fit():
    origin=[636409,487105,113.96136474609375]
    sp=np.loadtxt(D/'Spektrum_ONZ.csv',delimiter=',',skiprows=1)-origin
    f=np.loadtxt(D/'ONZ_pair.csv',delimiter=',',skiprows=1)
    wf=f[(f[:,0]>636550)&(f[:,3]==6),:3]-origin
    walls={}
    for name,p,chain,hi in [
        ("Spektrum",sp,[(57.4,196.7),(74.8,167.9),(88.,176.),None,(101.5,197.),(89.5,216.2),(57.4,196.7)],90),
        ("WFC",wf,[(215.,57.),(262.62,74.38),(273.53,44.54),(226,27)],125)]:
        walls[name]=[plane(p[(p[:,2]>40)&(p[:,2]<hi)],a,b)
                     for a,b in zip(chain,chain[1:]) if a and b]
        assert max(w['median'] for w in walls[name])<.09
    drum=cylinder(sp,92,103)
    assert drum['median']<.1
    t=np.subtract(walls['Spektrum'][0]['b'],walls['Spektrum'][0]['a'])
    t=t/np.linalg.norm(t)
    normal=np.array([-t[1],t[0]])
    along=(sp[:,:2]-drum['center'])@normal
    z=sp[(abs(along+18.85)<.20)&(sp[:,2]>39)&(sp[:,2]<90),2]
    test=np.arange(3.2,4.2,.005)
    pitch=float(test[np.argmax(abs(np.exp(2j*np.pi*z[:,None]/test).mean(0)))])
    assert abs(pitch-3.75)<.07
    # Lower edge of the high roof in local WFC coordinates. Use a smooth
    # interpolant at 5 m intervals, not a tracing of the raster stair steps.
    w=(wf[:,:2]-[225.95,27.15])@np.array([[.9397,-.342],[.342,.9397]])
    pts=w[(wf[:,2]>142.65)&(wf[:,2]<143.28)]
    edge=[[x,float(np.percentile(pts[abs(pts[:,0]-x)<.55,1],2))] for x in range(1,50)
          if (abs(pts[:,0]-x)<.55).sum()>6]
    return dict(walls=walls,drum=drum,upper=cylinder(sp,103.5,112),pitch=pitch,
                blade=edge,origin=origin,sources=["Spektrum_ONZ.csv","ONZ_pair.csv","WFC_v1_grid.json"],
                note="Residuals on inliers. Spektrum rectangular wings regularized orthogonally to the fitted west wall. Roof radii, steps, screen, panel spacing and office finishes approximate.")


# Rectified sources at full native z21. Coordinates hand picked on the
# one-sixth inspection sheet. Output colour used only behind the separate glass.
PHOTOS={
    "SpektrumW":("E",(1170901,690487,20,13),(95,40),[(162,247),(202,225),(207,509),(169,541)]),
    "SpektrumS":("N",(1170900,690478,13,20),(112,125),[(108,303),(150,279),(162,462),(122,504)]),
    "WFCsouth":("N",(1170912,690485,15,24),(199,260),[(85,254),(277,200),(246,549),(70,605)]),
    "WFCnorth":("S",(1170911,690501,15,24),(75,175),[(101,205),(270,159),(272,535),(104,587)]),
}


def references(photos=PHOTOS):
    for name,(k,(x,y,w,h),offset,quad) in photos.items():
        dest=D/f"{name}_office_z21.png"
        assert not dest.exists()
        canvas=Image.new("RGB",(w*256,h*256))
        for a in range(w):
            for b in range(h):
                tile=f'{x+a}_{y+b}.jpg'
                path=next((CACHE/c/tile for c in (f'onz_z21_{k}',f'u2022_pop_{k}_wymaskowane')
                           if (CACHE/c/tile).is_file()),None)
                if path is None:
                    raise FileNotFoundError(tile)
                with Image.open(path) as im:
                    canvas.paste(im,(a*256,b*256))
        full=np.rot90(np.asarray(canvas),"NESW".index(k)).copy()
        width,height=(288,1248) if name.startswith('Spektrum') else (960,1792)
        H=cv2.getPerspectiveTransform(np.float32((np.array(quad)+offset)*6),
             np.float32(((0,0),(width-1,0),(width-1,height-1),(0,height-1))))
        rgb=cv2.warpPerspective(full,H,(width,height),flags=cv2.INTER_CUBIC).astype(np.float32)
        v=rgb.mean(axis=2)
        local=cv2.GaussianBlur(v,(0,0),18)
        value=61+16*np.log((local+15)/(np.median(v)+15))+52*(v-local)/(local+30)
        rgb=value[:,:,None]*[.78,.99,1.12]+.25*(rgb-v[:,:,None])
        Image.fromarray(np.uint8(np.clip(rgb,10,170))).save(dest)
        del full,canvas


def skysawa():
    photos={
        "SKYSAWA_S":("N",(1170906,690483,11,20),(80,40),[(104,252),(220,217),(217,552),(106,571)]),
        "SKYSAWA_W":("E",(1170908,690496,20,11),(80,40),[(81,85),(130,145),(146,423),(95,471)]),
    }
    data=np.loadtxt(D/'SKYSAWA_ONZ.csv',delimiter=',',skiprows=1)-[636409,487105,113.96136474609375]
    points=data[(data[:,2]>73)&(data[:,2]<144)]
    south=plane(points,(136,86),(163,96))
    assert south['median']<.1
    q=data[(data[:,2]>157.9)&(data[:,2]<159.4),:2]
    ring=cv2.approxPolyDP(cv2.convexHull(q.astype("float32")),1.15,True)[:,0,:]
    assert len(ring)==6
    # Begin at west tip, following the south frontage.
    ring=np.roll(ring,-int(ring[:,0].argmin()),axis=0)
    if ring[1,1]>ring[0,1]:
        ring=ring[[0,5,4,3,2,1]]
    references(photos)
    with (D/"SKYSAWA_fit.json").open("x") as f:
        json.dump(dict(south=south,crown=ring.tolist(),photo_quads=photos,
                  note="Only the south shaft has dense wall returns. Remaining shaft faces follow the roof outline and survey shell."),f,indent=2)
    print("SKYSAWA",south["n"],"south returns, median %.3f m"%south["median"])


if __name__=="__main__":
    import sys
    if "--skysawa" in sys.argv:
        skysawa()
        sys.exit(0)
    result=fit()
    result["photo_quads"]=PHOTOS
    references()
    with (D/"Spektrum_WFC_fit.json").open("x") as f:
        json.dump(result,f,indent=2)
    for k,v in result["walls"].items():
        print(k,sum(w["n"] for w in v),"wall inliers, median errors < %.3f m"%max(w["median"] for w in v))
    print("Drum radius %.2f m, pitch %.3f m"%(result['drum']['radius'],result['pitch']))
