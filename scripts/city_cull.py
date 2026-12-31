"""Drop what one camera cannot see, in memory, before a single still (Blender; used by city_aerials.py).

The whole city does not fit in the graphics memory of this laptop and spills into RAM. view() keeps the camera's field of view plus 300 m on every side
(shadows and reflections from just outside the picture stay), and leaves out window sills, balconies and lamps too far away to cover a pixel.
"""
import bpy
import numpy as np
from mathutils import Vector

FIELD = {"FLOAT_COLOR": ("color", 4, np.float32), "FLOAT_VECTOR": ("vector", 3, np.float32), "FLOAT2": ("vector", 2, np.float32), "FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "BOOLEAN": ("value", 1, bool)}
FAR = {"City | detail boxes": 3000., "City | lamps": 1500.}                     # metres from the camera
HIGH = {"City | detail boxes": 1200., "City | trim": 2000., "City | lamps": 1200.}      # cameras above 350 m: thinner than a pixel beyond this, whatever the length


def get(c, k, n, t): a = np.empty(len(c) * n, t); c.foreach_get(k, a); return a.reshape(-1, n) if n > 1 else a


def subset(me, test):
    """New mesh with the faces (or loose points) whose centre passes the test, all attributes kept."""
    v = get(me.vertices, "co", 3, np.float32); new = bpy.data.meshes.new(me.name)
    if len(me.polygons):
        n, vi = get(me.polygons, "loop_total", 1, np.int32), get(me.loops, "vertex_index", 1, np.int32); st = np.r_[0, np.cumsum(n)[:-1]]; c = np.add.reduceat(v[vi], st) / n[:, None]; size = np.linalg.norm(np.maximum.reduceat(v[vi], st) - np.minimum.reduceat(v[vi], st), axis=1); f = test(c, size); k = np.repeat(f, n)
        used = np.zeros(len(v), bool); used[vi[k]] = True; at = np.cumsum(used) - 1; n = n[f]; new.vertices.add(int(used.sum())); new.loops.add(int(k.sum())); new.polygons.add(int(f.sum())); new.loops.foreach_set("vertex_index", at[vi[k]].astype(np.int32)); new.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(n)[:-1]].astype(np.int32)[:len(n)])
    else: used = test(v, None); f = k = used[:0]; new.vertices.add(int(used.sum()))
    new.vertices.foreach_set("co", v[used].ravel()); [new.materials.append(m) for m in me.materials]; pick = {"POINT": used, "FACE": f, "CORNER": k}
    for a in me.attributes:
        if a.name.startswith(".") or a.name == "position" or a.domain not in pick: continue
        key, w, t = FIELD[a.data_type]; q = get(a.data, key, w, t)[pick[a.domain]]; b = new.attributes.get(a.name) or new.attributes.new(a.name, a.data_type, a.domain); b.data.foreach_set(key, q.ravel())
    if len(me.polygons): new.update(calc_edges=True)
    return new, len(f) or len(used), int(f.sum()) if len(f) else int(used.sum())


def view(p, aim, lens, sensor=36., aspect=16 / 9, pad=300., path=None, keep=None):
    """path: list of (position, aim); then everything seen from any of them stays. keep: list that receives (object, full mesh) and (object, None), for back()."""
    cams = [(np.array(a, float), np.array((Vector(b) - Vector(a)).to_track_quat("-Z", "Y").to_matrix())) for a, b in path or [(p, aim)]]; p = np.array(p); tx = sensor / 2 / lens; ty = tx / aspect; total = left = 0; high = p[2] > 350; limit = HIGH if high else FAR
    def sees(c, far=1e9, more=0., size=None): return np.any([one(c, a, r, far, more, size) for a, r in cams], 0)
    def one(c, p, r, far, more, size): q = (c - p) @ r; d = -q[:, 2]; g = np.maximum(d, 0); w = pad + more; return (d > -w) & ((d < far) | (False if size is None else size > d * .0015)) & (abs(q[:, 0]) < tx * g + w) & (abs(q[:, 1]) < ty * g + w)
    for o in list(bpy.data.objects):
        if o.type != "MESH" or not len(o.data.vertices) or "prototype" in o.name or o.hide_render: continue
        # Long river triangles can intersect the frame even with centres far outside.
        if o.name.startswith(("City |", "Real |", "Ground |")) and o.name not in ("City | ground", "City | water") and len(o.data.vertices) > 5000:
            old = o.data; new, a, b = subset(old, lambda c, size: sees(c, limit.get(o.name, 1e9), 0., None if high else size)); total += a; left += b; name = old.name; o.data = new
            if keep is not None: old.use_fake_user = True; keep.append((o, old))
            elif not old.users: bpy.data.meshes.remove(old)
            new.name = name
        elif not o.name.startswith(("City |", "Real |", "Ground |")):
            if keep is not None: keep.append((o, None))
            b = np.array([o.matrix_world @ Vector(q) for q in o.bound_box]); o.hide_render = not bool(sees(b.mean(0)[None], more=float(np.linalg.norm(b.max(0) - b.min(0)) / 2))[0])
    print("CULL kept", left, "of", total, "faces and points; hidden objects", sum(o.hide_render for o in bpy.data.objects), flush=True)


def back(keep):
    """Undo view(..., keep=keep): the next camera of the same session starts from the whole city."""
    for o, old in keep:
        if old is None: o.hide_render = False; continue
        new = o.data; name = new.name; o.data = old; old.use_fake_user = False; bpy.data.meshes.remove(new); old.name = name
