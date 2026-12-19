"""Shortlist nearby, similarly sized apartment buildings for visual review."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json
import math
import onz_context_data as context
from PIL import Image, ImageDraw
import numpy as np

D = Path(__file__).resolve().parents[1]/"output/diagnostics"

# Visually reviewed in Warsaw_repeat_v1.jpg. Bay, opening width, glass
# height and light count are inferred for distant views, in metres.
GROUPS = [
    ([11833,162912], [3.15,1.66,1.48,2]),
    ([37193,37192,130977], [3.55,2.24,1.52,3]),
    ([68767,75886], [3.05,1.58,1.48,2]),
    ([135256,122808], [3.10,1.76,1.50,2]),
    ([122809,155304], [3.20,1.76,1.48,2]),
]


def visible_manifest():
    # Roof and footprint review only. No window measurements in this area.
    groups=[
        ([42039,81816,90790,75856,127739],[3.10,1.76,1.50,2]),
        ([76349,131106,131107,26162],[3.05,1.58,1.48,2]),
        ([1774,122617,91880],[3.15,1.66,1.48,2]),
    ]
    m=json.loads((D/"Warsaw_repeat_manifest.json").read_text())
    reviewed={r["id"]:r for r in json.loads((D/"Warsaw_visible_v1.json").read_text())}
    for ids,profile in groups:
        for fid in ids:
            assert reviewed[fid]["storeys"] in (4,5) and fid not in m["reviewed_block_ids"]
            m["inferred_apartments"][str(fid)]=profile
            m["reviewed_block_ids"].append(fid)
    m["views"]["apartments"]=None
    m["source_note"]="BDOT10k apartment outlines and storeys. Inferred windows and rooftop equipment."
    db=context.ogr.Open(str(next(context.DB.glob("*__OT_BUBD_A.gpkg"))))
    layer=db.GetLayer()
    blocked={}
    for fid,_,parts,*_ in m["buildings"]:
        if fid not in m["reviewed_block_ids"]:
            continue
        ring=parts[0][0]
        for j,(a,b) in enumerate(zip(ring,ring[1:]+ring[:1])):
            if math.dist(a,b)<5:
                continue
            segment=context.ogr.Geometry(context.ogr.wkbLineString)
            for f in (.015,.985):
                x,y=np.array(a)*(1-f)+np.array(b)*f+m["origin"]
                segment.AddPoint_2D(float(x),float(y))
            layer.SetSpatialFilter(segment.Buffer(.22))
            if any(other.GetFID()!=fid and other["KATEGORIAISTNIENIA"]!="zniszczony"
                   for other in layer):
                blocked.setdefault(str(fid),[]).append(j)
    m["shared_edges"]=blocked
    print(len(m["reviewed_block_ids"]),"reviewed,",sum(map(len,blocked.values())),"edges excluded")
    with (D/"Warsaw_visible_manifest.json").open("x") as f:
        json.dump(m,f,separators=(",",":"))


def manifest():
    m=json.loads((D/"Warsaw_ONZ_context_refined_data.json").read_text())
    reviewed={r["id"]:r for r in json.loads((D/"Warsaw_repeat_v1.json").read_text())}
    profiles={}
    for ids,profile in GROUPS:
        for fid in ids:
            assert fid not in profiles and set(ids)-{fid}<=set(reviewed[fid]["peers"])
            profiles[fid]=profile
    m.update(base="ONZ_panel_z21.blend",profile="warsaw_context",
             views=dict.fromkeys(["skyline","aerial","repeat"]),
             reviewed_block_ids=list(profiles),inferred_apartments=profiles)
    with (D/"Warsaw_repeat_manifest.json").open("x") as f:
        json.dump(m,f,separators=(",",":"))


def candidates(m,layer):
    for fid,n,parts,*z in m["buildings"]:
        if not (4<=n<=13 and len(parts)==1 and len(parts[0])==1):
            continue
        feat=layer.GetFeature(fid)
        if feat["PRZEWAZAJACAFUNKCJABUDYNKU"]!="budynek wielorodzinny":
            continue
        a=np.array(parts[0][0])
        delta=np.roll(a,-1,axis=0)-a
        lengths=np.linalg.norm(delta,axis=1)
        u=delta[lengths.argmax()]/lengths.max()
        w,h=sorted([np.ptp(a@u),np.ptp(a@[-u[1],u[0]])],reverse=True)
        if not (24<w<125 and 9<h<21 and lengths.max()>.72*w):
            continue
        area=abs(np.sum(a[:,0]*delta[:,1]-a[:,1]*delta[:,0]))/2
        if area<.90*w*h or abs(feat.GetGeometryRef().GetArea()-area)>1:
            continue
        yield dict(id=fid,storeys=int(n),length=round(w,1),depth=round(h,1),
                   centre=((a.max(0)+a.min(0))/2).tolist())


def in_frame(row):
    p=np.array([*row["centre"],1.55*row["storeys"]])
    for aim,off,lens in [((140,230,48),(-855,-300,900),36),((190,110,97),(-915,-405,590),44)]:
        d=-np.array(off)/np.linalg.norm(off)
        right=np.cross(d,[0,0,1])
        right/=np.linalg.norm(right)
        v=p-np.array(aim)-off
        if v@d>0 and abs(v@right)*lens<18*(v@d) and abs(v@np.cross(right,d))*lens<10.125*(v@d):
            return True
    return False


def main():
    m=json.loads((D/"Warsaw_ONZ_context_refined_data.json").read_text())
    db=context.ogr.Open(str(next(context.DB.glob("*__OT_BUBD_A.gpkg"))))
    rows=list(candidates(m,db.GetLayer()))
    for r in rows:
        r["peers"]=[s["id"] for s in rows if r!=s and r["storeys"]==s["storeys"]
            and abs(r["length"]-s["length"])<2 and abs(r["depth"]-s["depth"])<1
            and math.dist(r["centre"],s["centre"])<260]
    matches=sorted((r for r in rows if r["peers"]),key=lambda r:min([r["id"]]+r["peers"]))
    tag="Warsaw_repeat_v1"
    if "--visible" in sys.argv:
        tag="Warsaw_visible_v1"
        previous=json.loads((D/"Warsaw_repeat_manifest.json").read_text())
        matches=sorted((r for r in rows if r["id"] not in previous["reviewed_block_ids"]
                       and in_frame(r)),key=lambda r:-r["storeys"])
    print(len(rows),"complete apartment slabs,",len(matches),"shortlisted")
    image=Image.open(D/m["photo"])
    w,s,e,n=m["bounds"]
    sheet=Image.new("RGB",(750,140*math.ceil(len(matches)/5)))
    draw=ImageDraw.Draw(sheet)
    for j,r in enumerate(matches):
        x,y=r["centre"]
        i,k=round((x-w)*image.width/(e-w)),round((n-y)*image.height/(n-s))
        a,b=j%5*150,j//5*140
        sheet.paste(image.crop((i-74,k-60,i+74,k+60)),(a,b+18))
        draw.text((a+3,b+2),f'{r["id"]}  {r["storeys"]}F  {r["length"]}m',fill="white")
    with (D/(tag+".json")).open("x") as f:
        json.dump(matches,f,indent=2)
    with (D/(tag+".jpg")).open("xb") as f:
        sheet.save(f,"JPEG",quality=92)


if __name__=="__main__":
    if "--expand" in sys.argv:
        visible_manifest()
    elif "--manifest" in sys.argv:
        manifest()
    else:
        main()
