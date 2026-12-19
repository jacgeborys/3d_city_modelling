"""Generate a portable visual shortlist and survey-wall ledger for ONZ_district."""
import base64,csv,io,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from onz_register import D,Image,np,json

# Visual judgments for this scene. Wall indices belong to the derived Blender mesh.
groups=[
("Q22 · north face and south return",[7941,7942,7979],
 "An entire roof and street appear on the north glass. The south return repeats diagonal bands. Check the footprint against the source, then extend the existing Q22 window system over confirmed walls."),
("Northeast tower · local (230, 270) m",[3983,3981,3984],
 "The south face repeats roof fragments over several floors. Only 41% of its sample grid clears other buildings and the frame edge. Fit the three elevations as one tower."),
("Residential slabs · east sides",[1646,1381,213],
 "The same obstruction repeats across the lower rows. Test a shared east elevation on these three before tackling individual apartments. The west elevations already have modelled windows."),
("Western boundary · local (−327, −30) m",[3727,3723,116],
 "A dark band interrupts the vertical window pattern. The blank plane at the district cut needs a larger survey extent. Keep that cut out of close views."),
("Southeast tower · local (290, −210) m",[906,7949,8175],
 "A horizontal roof crosses the lower part of the west face. Split the podium from the upper glazing before matching the two levels."),
("WFC · retain the main bands",[6193,6194,6195],
 "The bands read well at district scale. Check the east edge for neighbouring walls and the top of the south face for roof spill. Leave the existing recessed west windows in place.")
]
def embedded(img):
    buf=io.BytesIO()
    img.convert('RGB').save(buf,'JPEG',quality=93)
    return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()

def main(tag):
    data=json.loads((D/'ONZ_wall_quality.json').read_text())
    atlas=Image.open(D/'ONZ_wall_quality.jpg')
    raw=json.loads((D/'ONZ_district_input.json').read_text())
    ranks={j:i for i,(_,ids,_) in enumerate(groups,1) for j in ids}
    rows={}
    total=direct=painted=0
    for j,c in raw:
        v=np.array(c)
        x,y,z=v.mean(axis=0)
        area=np.linalg.norm(v[1]-v[0])*np.linalg.norm(v[3]-v[0])
        l,t,w,h,view,f,cos,spread=data["records"][str(j)]
        total+=area;direct+=area*f;painted+=area*(f>0)
        status='off-frame' if view=='-' else 'blocked' if not f else 'partial' if f<1 else 'clear'
        rows[j]=[j,ranks.get(j,''),round(x,2),round(y,2),round(z,2),round(area,1),view,status,f,cos,spread,int(j in data['z21']),l,t,w,h]
    with (D/(tag+'.csv')).open('x',newline='') as f:
        writer=csv.writer(f)
        writer.writerow("wall priority x_m y_m z_m area_m2 source visibility visible_share angle_cosine shift_spread_m z21_intersection atlas_x atlas_y width_px height_px".split())
        writer.writerows(rows.values())
    html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rondo ONZ · Façade review</title>
<style>body{margin:4vw auto;max-width:980px;padding:0 18px;font:16px/1.5 system-ui;color:#172734;background:#f4f5f2}
h1,h2{line-height:1.13;letter-spacing:-.03em}h1{font-size:clamp(34px,6vw,65px);margin:18px 0}
p{max-width:78ch} small,figcaption{font-size:13px;color:#425967}a{color:#056053}
section{padding:10px 0 24px;border-top:1px solid #9faeac}div{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
figure{margin:0}figure img{background:#dce1e0;width:100%;height:220px;object-fit:contain}
summary{cursor:pointer;font-weight:600;margin:12px 0}img{max-width:100%}button{padding:8px 12px}
@media(max-width:580px){figure img{height:150px}figcaption{font-size:11px}}</style>
<small>WARSAW &nbsp; / &nbsp; RONDO ONZ &nbsp; / &nbsp; 700 × 700 M</small>
<h1>Façades to fix first</h1>"""
    html+=f"""<p>About {direct/total:.0%} of survey wall area has a direct sight line in the sampled images.
Including repeated parts of partly hidden walls brings the textured area to {painted/total:.0%}.
These estimates include backing behind existing geometry. A clear sight line does not guarantee a correct match.</p>
<p><a href="{tag}.csv">All {len(raw):,} survey sections</a> · <a href="../renders/ONZ_district_audit.png">North view</a> · <a href="../renders/ONZ_district_reverse.png">Reverse view</a></p>"""
    for suffix,label in [('detail','Textured district'),('control','Same camera before projection')]:
        im=Image.open(D.parent/'renders'/f'ONZ_district_{suffix}.png')
        im.thumbnail((1200,675))
        html+=f'<details {"open" if suffix=="detail" else ""}><summary>{label}</summary><img src="{embedded(im)}" alt="{label}"></details>'
    html+='<p>Ranked by visible errors and the number of walls a single fix could improve. Each crop shows the assigned texture. Percentages estimate the visible fraction before any repetition.</p>'
    for i,(name,indices,note) in enumerate(groups,1):
        html+=f'<section><h2>{i}. {name}</h2><p>{note}</p><div>'
        for j in indices:
            r=rows[j]
            x,y,w,h=r[-4:]
            im=atlas.crop((x,y,x+w,y+h))
            im.thumbnail((620,460))
            label=f'Wall {j} · {r[6]} · {r[8]:.0%}' if r[8] else f'Wall {j} · neutral'
            html+=f'<figure><img alt="{label}" src="{embedded(im)}"><figcaption>{label}</figcaption></figure>'
        html+='</div></section>'
    html+='<section><h2>Source detail near WFC</h2><p>Export on the left and cached zoom 21 on the right. The maximum level on the live service is unconfirmed.</p>'
    html+=f'<img alt="Matched window crops" src="{embedded(Image.open(D/"ONZ_wall_quality_export_vs_z21.jpg"))}"></section>'
    html+='<small>Warsaw / MGGP AERO 2022 obliques · GUGiK 2025 LiDAR and orthophoto · Wall numbers refer to the Blender survey mesh in ONZ_district.blend. Coordinates in local metres.</small></html>'
    with (D/(tag+'.html')).open('x',encoding='utf-8') as f:f.write(html)
    print(tag,len(rows),len(ranks),round(direct/total,4),round(painted/total,4))

if __name__=='__main__':main(sys.argv[1])
