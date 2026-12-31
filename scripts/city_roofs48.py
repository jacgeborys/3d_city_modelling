"""View definitions and optional Warsaw additions for the prepared city."""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'output/audit48/roofs.json'


def theatre(x,y,z):
    a = math.radians(36.3)
    c,s = math.cos(a),math.sin(a)
    return 790+c*x-s*y,1220+s*x+c*y,z-3.89


def gallery(x,y,z):
    a = math.radians(22.61)
    return 892+math.cos(a)*x-math.sin(a)*y,711+math.sin(a)*x+math.cos(a)*y,z


SHOTS = {
    'obozowa': ((-3050,1370,263),(-2808,1460,-4),33),
    'gdanski_east': ((1104,3041,199),(1010,3263,-20),35),
    'poniatowski_west': ((2240,-218,349),(1990,60,-11),39),
    'paryska': ((4250,-756,238),(4151,-505,-24),38),
    'paryska_wide': ((4435,-1040,663),(4220,-470,-25),34),
    'roads_east': ((3916,-865,249),(3868,-618,-20),35),
    'roads_south': ((360,-1980,235),(502,-1738,-1),35),
    'district_centre': ((973,260,116),(904,363,20),46),
    'district_nw': ((-1021,1413,147),(-1116,1594,16),42),
    'district_se': ((1112,-835,145),(1270,-743,11),37),
    'zacheta': (gallery(103,-30,45),gallery(7,6,9),46),
    'teatr': (theatre(59,190,93),theatre(0,-23,14),40),
    'teatr_rear': (theatre(-140,-290,142),theatre(0,-60,18),45),
    'teatr_side': (theatre(248,28,119),theatre(0,-51,14),41),
    'roofs_south': ((110,-995,175),(178,-841,10),36),
    'roofs_north': ((616,357,182),(738,584,13),34),
}


def north():
    import json
    import bpy
    import city_towers8 as T
    data = json.loads(DATA.read_text())
    # Inferred facade colours, floor counts, spacing, opening width and roof tone.
    styles = {
        '91060': ((.49,.47,.42),5,2.52,1.93,(.045,.049,.051)),
        '11584': ((.47,.45,.39),12,2.71,1.57,(.06,.062,.059)),
        '127759': ((.45,.42,.35),2,2.44,1.87,(.045,.046,.048)),
        '11585': ((.51,.445,.357),6,2.98,1.56,(.043,.044,.042)),
        '81816': ((.48,.46,.39),5,2.73,1.66,(.035,.037,.039)),
        '59271': ((.53,.47,.38),4,2.86,1.61,(.057,.069,.061)),
    }
    T.L["MATS"].update({m.name[5:]: m for m in bpy.data.materials
                        if m.name.startswith("LM | ") and "." not in m.name[-4:]})
    sites = T.T5.SITES
    saved = sites[:]
    sites.clear()
    try:
        for fid,q in data.items():
            wall,count,pitch,win,roof = styles[fid]
            floor = q["levels"][0]["z"]/count
            name = 'north48_'+fid
            T.STYLE[name] = T.S(wall, floor=floor,pitch=pitch,win=win,lo=.83,
                                hi=floor-.49,deep=.23,cornice=.19,
                                sill=(.48,.45,.4),courses=(floor,),
                                balcony=((.4,.39,.35),.32) if fid=='11584' else None)
            T.DECK[name] = roof
            T.T5.zones_out(int(fid))
            s,kit,mats = T.site(name,q)
            for x,y,a,b,yaw,lo,hi in q["plant"]:
                z = q["ground"]+hi
                kit.box((x,y,z-.03),(a+.15,b+.15,.13),"plant2",yaw)
                if min(a,b)>1.4:
                    kit.box((x,y,z+.09),(a*.75,b*.77,.09),"plant",yaw)
            T.done(name,s,kit,mats,q,more=.3)
        T.T5.clear_all()
    finally:
        sites[:] = saved
    print('NORTH48',len(data),'buildings',sum(len(q['plant']) for q in data.values()),'clusters',flush=True)


def build(views=None):
    """Apply local patches in memory. Prepared city meshes are kept on disk."""
    import bpy
    import sys
    if views is None:
        key = sys.argv[sys.argv.index('--shots')+1] if '--shots' in sys.argv else ''
        views = [SHOTS[key]] if key in SHOTS else []
    def close(x,y):
        return not views or any(math.hypot(x-p[0],y-p[1]) < 520 for _,p,_ in views)
    if close(820,1180) and not bpy.context.scene.get('teatr48'):
        import city_teatr
        city_teatr.build()
        bpy.context.scene['teatr48'] = True
    if close(178,-841) and (ROOT/'output/audit47/block.json').exists() and not bpy.context.scene.get('south48'):
        import city_block47
        city_block47.build()
        bpy.context.scene['south48'] = True
    if close(740,580) and DATA.exists() and not bpy.context.scene.get('north48'):
        north()
        bpy.context.scene['north48'] = True
    if close(892,711) and not bpy.context.scene.get('gallery49'):
        import city_zacheta
        city_zacheta.build()
        bpy.context.scene['gallery49'] = True
    import city_roofs49
    city_roofs49.build(views)
    bpy.context.view_layer.update()
