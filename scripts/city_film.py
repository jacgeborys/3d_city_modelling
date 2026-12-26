"""Camera path and frame loop for a short film of the detailed city (Blender; used by city_aerials.py --real2 --film NAME --frames 1:288).

One slow drone move over the Vistula embankment to the Royal Castle with the skyline behind it. Traffic from traffic_film.npz (`city_traffic.py 16 sim traffic_film.npz`).
Frames: output/film/TAG/0001.png ... (existing ones are skipped). scripts/city_film.sh renders in blocks and encodes.
"""
import math, time
import bpy
import numpy as np
from mathutils import Quaternion, Vector
import city_flyover as F
FPS = 24; LENS = 32; AT = []      # AT: chosen frames only (--at 1,96)
FILMS = {"bridge": (16., np.array([(0., 1730, 2120, 118, 1080, 1560, -15), (5.6, 1560, 1935, 98, 1070, 1570, -14), (10.8, 1420, 1790, 84, 1050, 1565, -12), (16., 1290, 1672, 70, 1020, 1548, -8)], float)),
    "castle": (12., np.array([      # seconds, position, aim
(0., 1668, 2035, 158, 965, 1445, -6), (4., 1580, 1960, 136, 972, 1452, -5), (8., 1488, 1880, 115, 970, 1445, 1), (12., 1395, 1790, 98, 940, 1400, 8)], float))}


def path(name):
    end, keys = FILMS[name]; F.PATH = keys; n = round(end * FPS); t = np.arange(n) / FPS; u = t / end; u = u + .035 * np.sin(2 * math.pi * u - math.pi) / math.pi      # nearly even speed, softer at both ends
    q = F.spline(np.clip(u, 0, 1) * end); sway = lambda a, *w: a * sum(np.sin(2 * math.pi * t / p + o) / (i + 1) for i, (p, o) in enumerate(w)); q[:, 2] += sway(.35, (5.3, .4), (2.9, 2.)); q[:, 5] += sway(.6, (4.7, 0.), (2.3, 1.1)); return q, np.radians(sway(.15, (6.1, .7), (2.9, 1.9)))


def samples(name, n=7): q, _ = path(name); return [(tuple(p[:3]), tuple(p[3:])) for p in q[np.linspace(0, len(q) - 1, n).astype(int)]]


def render(name, tag, cam, cars, light, frames, step, root):
    sc = bpy.context.scene; q, roll = path(name); out = root / "output/film" / tag; out.mkdir(parents=True, exist_ok=True); r = sc.render; r.fps = FPS; cam.rotation_mode = "QUATERNION"; cam.data.lens = LENS; cam.data.clip_start = 5; last = None
    r.use_motion_blur = True; r.motion_blur_shutter = .4; sc.eevee.motion_blur_steps = 1
    for i in range(len(q)):
        k = (Vector(q[i, 3:]) - Vector(q[i, :3])).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), roll[i])
        if last and last.dot(k) < 0: k.negate()
        last = k; cam.location = q[i, :3]; cam.rotation_quaternion = k; cam.keyframe_insert("location", frame=i + 1); cam.keyframe_insert("rotation_quaternion", frame=i + 1)
    a, b = frames
    for f in AT or range(a, min(b, len(q)) + 1, step):
        file = out / f"{f:04d}.png"
        if file.exists(): continue
        s = time.time(); sc.frame_set(f); t = (f - 1) / FPS; light(t, q[f - 1, :3]); F.pose(cars, t + .5); r.filepath = str(file); bpy.ops.render.render(write_still=True); print("FILM frame", f, round(time.time() - s, 1), flush=True)
