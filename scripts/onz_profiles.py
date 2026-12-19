"""Apply repeatable window geometry to reviewed walls in the district survey."""
from collections import Counter
import json
import math
from random import Random

import bpy
from mathutils import Vector

from facade_instances import Wall, palette_group


def opposite_wall(mesh, seed):
    """Find a straight opposite elevation across a narrow slab footprint."""
    perpendicular = seed.normal.xy.normalized()
    parallel = Vector((-perpendicular.y, perpendicular.x))
    matches = []
    for candidate in mesh.polygons:
        if candidate.loop_total != 4 or abs(candidate.normal.z) > .001:
            continue
        delta = candidate.center - seed.center
        if (candidate.normal.dot(seed.normal) < -.93
                and 12 < delta.xy.dot(perpendicular) < 23
                and abs(delta.xy.dot(parallel)) < 9
                and abs(delta.z) < 3
                and .80 < candidate.area/seed.area < 1.20):
            matches.append(candidate)
    if len(matches) != 1:
        raise ValueError(f"Slab wall {seed.index} has {len(matches)} opposite candidates")
    return matches[0]


def select_faces(mesh, spec):
    faces = {}
    for family in spec["buildings"]:
        selector = family["select"]
        if "ids" in selector:
            selected = [mesh.polygons[i] for i in selector["ids"]]
        elif "opposite" in selector:
            selected = [opposite_wall(mesh,mesh.polygons[i]) for i in selector["opposite"]]
        else:
            centre = Vector(selector["centre"])
            selected = [
                p for p in mesh.polygons
                if p.loop_total == 4 and abs(p.normal.z) < .001
                and (p.center.xy - centre).length < selector["radius"]
                and abs(p.center.z - selector["mid_z"]) < .1
                and p.area >= selector["min_area"]
            ]
        if len(selected) != family["expected"]:
            raise ValueError(f"{family['name']} selected {len(selected)} faces")
        for p in selected:
            if p.index in faces or p.loop_total != 4 or abs(p.normal.z) > .001:
                raise ValueError(f"Unexpected polygon {p.index}")
            faces[p.index] = family
    return faces


def surface_to_wall(mesh, polygon, label):
    points = [mesh.vertices[i].co for i in polygon.vertices]
    a, b, c, d = points
    if not (abs(a.z-b.z)<.001 and abs(c.z-d.z)<.001 and a.z<c.z
            and (a.xy-d.xy).length<.001 and (b.xy-c.xy).length<.001):
        raise ValueError(f"Survey face {polygon.index} needs a rectangular span")
    # The survey rings run clockwise as seen from above. Their exterior is
    # left of the survey edge. Wall expects the exterior to be on the right.
    return Wall(f"{label} | wall {polygon.index}", b.xy, a.xy, a.z, c.z)


def curtain(wall, config, seed):
    bay, pitch, first = (config[k] for k in ("bay", "floor", "origin"))
    n = max(1, round(wall.width / bay))
    cols = [wall.width * i / n for i in range(n + 1)]
    z = [first + pitch*i for i in range(math.ceil((wall.lo-first)/pitch),
                                        math.floor((wall.hi-first)/pitch)+1)]
    levels = sorted({wall.lo, wall.hi, *(q for q in z if wall.lo+.12 < q < wall.hi-.12)})
    rng = Random(seed)
    joint = config["joint"]
    panels, probe = 0, None
    for x in cols:
        wall.box(0, max(0, x-joint), min(wall.width, x+joint), wall.lo, wall.hi, .016, .15)
    for lower, upper in zip(levels, levels[1:]):
        rail = min(config["band"], (upper-lower)*.46)
        wall.box(1, 0, wall.width, lower, lower+rail, .012, .13)
        for a,b in zip(cols,cols[1:]):
            wall.box(rng.choice((2,2,2,3,4)), a+joint, b-joint,
                     lower+rail, upper, .02, .10)
            panels += 1
            if probe is None:
                probe = [(a+b)*.5, (lower+rail+upper)*.5, .10]
    return panels, probe


def flush_glass(wall, config, seed):
    pitch, origin = config["floor"], config["origin"]
    count = max(1,round(wall.width/config["bay"]))
    columns = [wall.width*i/count for i in range(count+1)]
    levels = [origin+i*pitch for i in range(math.ceil((wall.lo+.04-origin)/pitch),
                                            math.floor((wall.hi-.04-origin)/pitch)+1)]
    if len(levels)<2:
        raise ValueError(f"No complete floor on {wall.name}")
    depth = .078
    wall.flush_glass(columns,levels,[2,2,2,3,4],0,1,.021,depth,seed)
    return count*(len(levels)-1), [columns[1]*.5,(levels[0]+levels[1])*.5,depth]


def punched(wall, config, seed):
    pitch, origin = config["floor"], config["origin"]
    count = max(2, round(wall.width / config["bay"]))
    bay = wall.width / count
    gap = max(.13, bay*config["pier"]/2)
    height = config["window_height"]
    panes, probe = 0, None
    for i in range(math.floor((wall.lo-origin)/pitch), math.ceil((wall.hi-origin)/pitch)):
        sill = origin+i*pitch
        head = sill+height
        if sill < wall.lo+.15 or head > wall.hi-.10:
            continue
        for col in range(count):
            x0,x1 = col*bay+gap, (col+1)*bay-gap
            wall.box(0, x0-.055, x1+.055, sill-.05, head+.05, .011, .154)
            wall.box(1, x0-.10, x1+.10, sill-.075, sill+.008, .015, .225)
            wall.box(2+((seed+col+i*5)%11 in (2,7)), x0,x1,sill+.025,head-.025,.154,.181)
            # Window splits are visible at close range. Align them across floors.
            if x1-x0>1.3:
                mid = (x0+x1)*.5
                wall.box(0,mid-.023,mid+.023,sill,head,.179,.20)
            panes += 1
            if probe is None:
                probe = [x0+(x1-x0)*.25, (sill+head)*.5, .181]
    return panes, probe


def build(scene, tag, spec, out, finish):
    survey = scene.objects["ONZ | survey envelopes"].data
    selection = select_faces(survey, spec)
    collection = bpy.data.collections.new(tag)
    scene.collection.children.link(collection)
    backing = {}
    palettes = {}
    records = []
    for index,family in selection.items():
        p = survey.polygons[index]
        previous = survey.materials[p.material_index].name
        if previous not in {"Survey ivory", "ONZ | Warsaw 2022 obliques"}:
            raise ValueError(f"Wall {index} already uses {previous}")
        key = family["palette"]
        if key not in palettes:
            donor = family.get("donor")
            if donor:
                backing[key] = bpy.data.materials[donor+" | interior"]
                mats = [bpy.data.materials[f"{donor} | {name}"]
                        for name in ("silicone","slab edge","clear","cool","light")]
            else:
                style = spec["palettes"][key]
                backing[key] = finish(key+" backing", style["wall"], .78, .02)
                mats = [finish(key+" frame", style["frame"], .44, .47),
                        finish(key+" spandrel", style["spandrel"], .56, .19)]
                mats.extend(finish(key+f" glass {i+1}", rgb, .29+i*.034, .40)
                            for i,rgb in enumerate(style["glass"]))
            survey.materials.append(backing[key])
            palettes[key] = palette_group(tag+" | "+key,mats)
        wall = surface_to_wall(survey,p,family["name"])
        layout = {"curtain":curtain,"punched":punched,"flush_glass":flush_glass}[family["type"]]
        count, probe = layout(wall,family,index)
        if not count:
            raise ValueError(f"No windows in wall {index}")
        p.material_index = survey.materials.find(backing[key].name)
        obj = wall.link(collection,palettes[key])
        obj["evidence"] = family["evidence"]
        obj["inferred"] = "End bay widths, frame sections, glass appearance and façade depths"
        records.append(dict(wall=index, object=obj.name, family=family["name"],
                            backing=backing[key].name, windows=count, parts=len(wall.slots), check=probe))
    survey.update()
    counts = Counter(rec["family"] for rec in records)
    print("Batch selected", dict(counts), flush=True)
    return dict(faces=records, parts=sum(rec["parts"] for rec in records),
                windows=sum(rec["windows"] for rec in records))


def verify(scene,data):
    survey=scene.objects["ONZ | survey envelopes"].data
    deps=bpy.context.evaluated_depsgraph_get()
    deps.update()
    checked=0
    for rec in data["faces"]:
        ob=scene.objects[rec["object"]]
        assert len(ob.data.vertices)==rec["parts"]
        p=survey.polygons[rec["wall"]]
        assert survey.materials[p.material_index].name==rec["backing"]
        x,z,depth=rec["check"]
        # Ray cast against temporarily realized shared boxes. Blender's scene
        # ray cast can miss instances held in a Geometry Nodes output.
        group=ob.modifiers[0].node_group
        output=next(n for n in group.nodes if n.type=="GROUP_OUTPUT")
        socket=output.inputs["Geometry"]
        previous=socket.links[0].from_socket
        realize=group.nodes.new("GeometryNodeRealizeInstances")
        group.links.new(previous,realize.inputs["Geometry"])
        group.links.new(realize.outputs["Geometry"],socket)
        try:
            deps.update()
            obj=ob.evaluated_get(deps)
            hit,where,*_=obj.ray_cast(Vector((x,-depth-.28,z)),Vector((0,1,0)),distance=.33)
            assert hit and abs(where.y+depth)<.017, (ob.name,tuple(where),depth)
        finally:
            group.nodes.remove(realize)
            group.links.new(previous,socket)
        checked+=1
    print("Batch checked",checked,"façades,",data["windows"],"glazed sections,",data["parts"],"shared parts",flush=True)
