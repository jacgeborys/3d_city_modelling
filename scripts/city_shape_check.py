"""Is the city the right shape? Compares the finished scene, looked at straight down, with the 2025 surface model (Blender writes, py -3.8 compares).

  in Blender: city_aerials.py ... --shapecheck      -> data/work/city/shape.npz (top of the model + 100 m on a 3 m grid, 6 x 6 km centre; trees, cars and masts left out)
  py -3.8 -W ignore scripts/city_shape_check.py     -> share of cells within 2 / 5 m, the worst buildings, output/diagnostics/city_shape.png (red: model too high, blue: too low)
"""
import sys
from pathlib import Path
import numpy as np
STEP, X0, X1, Y0, Y1 = 3., -2600., 3400., -2600., 3400.


def cast():
    """One picture straight down whose colour is the height (32 bit), instead of a million rays."""
    import bpy, time
    t = time.time(); sc = bpy.context.scene; r = sc.render; root = Path(__file__).resolve().parents[1]
    for o in list(sc.objects):
        if o.type not in ("MESH", "EMPTY") or any(k in o.name.lower() for k in ("tree", "crown", "leaf", "fly |", "city | cars", "lamp", "prototype", "marks", "beyond", "sky ")): o.hide_render = True
    print("SHAPECHECK empties", [(o.name, o.hide_render, o.instance_type, len(o.children)) for o in sc.objects if o.type == "EMPTY"][:8], "near Q22", [(o.name, o.type, o.hide_render) for o in sc.objects if "Q22" in o.name][:4], flush=True); m = bpy.data.materials.new("height"); m.use_nodes = True; n = m.node_tree.nodes; n.clear(); g = n.new("ShaderNodeNewGeometry"); x = n.new("ShaderNodeSeparateXYZ"); a = n.new("ShaderNodeMath"); a.operation = "ADD"; a.inputs[1].default_value = 100.; e = n.new("ShaderNodeEmission"); o = n.new("ShaderNodeOutputMaterial"); l = m.node_tree.links; l.new(g.outputs["Position"], x.inputs[0]); l.new(x.outputs[2], a.inputs[0]); l.new(a.outputs[0], e.inputs[0]); l.new(e.outputs[0], o.inputs[0])
    sc.view_layers[0].material_override = m; w = bpy.data.worlds.new("none"); w.use_nodes = True; w.node_tree.nodes.clear(); sc.world = w; [bpy.data.objects.remove(q) for q in [q for q in bpy.data.objects if q.type == "LIGHT"]]
    c = bpy.data.cameras.new("down"); c.type = "ORTHO"; c.ortho_scale = X1 - X0; c.clip_start, c.clip_end = 1., 1000.; q = bpy.data.objects.new("down", c); q.location = ((X0 + X1) / 2, (Y0 + Y1) / 2, 500.); sc.collection.objects.link(q); sc.camera = q
    r.engine = "BLENDER_EEVEE"; r.use_compositing = False; r.use_sequencer = False; r.resolution_x = r.resolution_y = int((X1 - X0) / STEP); r.resolution_percentage = 100; r.filter_size = 0.; sc.eevee.taa_render_samples = 1; sc.eevee.use_raytracing = False; sc.eevee.use_shadows = False; sc.view_settings.view_transform = "Raw"; r.image_settings.file_format = "OPEN_EXR"; r.image_settings.color_depth = "32"; r.image_settings.color_mode = "RGB"; r.filepath = str(root / "data/work/city/shape.exr"); bpy.ops.render.render(write_still=True); i = bpy.data.images.load(r.filepath); i.colorspace_settings.name = "Non-Color"; w_, h_ = i.size; p = np.empty(w_ * h_ * 4, np.float32); i.pixels.foreach_get(p); np.savez_compressed(root / ("data/work/city/shape_base.npz" if "--nofix" in sys.argv else "data/work/city/shape.npz"), z=p.reshape(h_, w_, 4)[..., 0] - 100); Path(r.filepath).unlink(); print("SHAPECHECK s", round(time.time() - t), flush=True)


def canopy(X, Y):
    """Tree crowns of the tree project (1 m tiles named left_bottom.tif), widened by one cell. Only tiles inside the area are opened."""
    import rasterio
    from scipy.ndimage import binary_dilation
    out = np.zeros(X.shape, bool); ex, ny = X[0] + 636409, Y[:, 0] + 487105; n = 0
    for f in Path("D:/QGIS/lidar/trees/data/lidar/warszawa_sheets_canopy").glob("*.tif"):
        l, b = map(int, f.stem.split("_")[:2])
        if l + 500 < ex.min() or l > ex.max() or b + 500 < ny.min() or b > ny.max(): continue
        with rasterio.open(f) as r: a = r.read(1); q = r.bounds; res = r.res[0]
        c, r_ = np.flatnonzero((ex > q.left) & (ex < q.right)), np.flatnonzero((ny > q.bottom) & (ny < q.top)); n += 1
        if len(c) and len(r_): v = a[np.ix_(((q.top - ny[r_]) / res).astype(int).clip(0, a.shape[0] - 1), ((ex[c] - q.left) / res).astype(int).clip(0, a.shape[1] - 1))]; out[r_[0]:r_[-1] + 1, c[0]:c[-1] + 1] |= (v > 0) & (v < 65000)
    print("canopy tiles", n, "share of area", round(float(out.mean()), 3)); return binary_dilation(out, iterations=1)


if __name__ == "__main__" and "--cast" not in sys.argv:
    import cv2
    from city_bridges_data import surface, nmt, ROOT, D
    from scipy.ndimage import binary_erosion, label, maximum_filter, median_filter, minimum_filter
    m = np.load(D / "shape.npz")["z"]; m[m < -90] = np.nan; xs, ys = np.arange(X0 + STEP / 2, X1, STEP), np.arange(Y0 + STEP / 2, Y1, STEP); X, Y = np.meshgrid(xs, ys); g = nmt(X, Y); h = surface(X.ravel(), Y.ravel()).reshape(X.shape) + g
    ground = m - g < 1.5; tree = canopy(X, Y); ok = np.isfinite(h) & np.isfinite(m) & ~(tree & ground); e = m - h; b = ok & ~ground
    q = m - g; r = ok & (h - g < .3) & (g > -34); print("ground cells", int(r.sum()), "model minus NMT median", round(float(np.median(q[r])), 2), "within .5 m", round(float((abs(q[r]) < .5).mean()), 3), "within 1 m", round(float((abs(q[r]) < 1).mean()), 3))
    core = b & binary_erosion(b, iterations=1) & (maximum_filter(m, 3) - minimum_filter(m, 3) < 4); print("roof cells away from edges", int(core.sum()), "within 2 m", round(float((abs(e[core]) < 2).mean()), 3), "within 5 m", round(float((abs(e[core]) < 5).mean()), 3), "median", round(float(np.median(e[core])), 2))
    tall = ok & (np.maximum(h, m) - g > 45); print("cells over 45 m", int(tall.sum()), "within 5 m", round(float((abs(e[tall]) < 5).mean()), 3))
    bad = ok & (abs(median_filter(e, 3)) > 12) & (np.maximum(h, m) - g > 25); k, n = label(bad); rows = []
    for i in range(1, n + 1):
        c = k == i
        if c.sum() >= 25: rows.append((float(abs(e[c]).mean() * c.sum()), int(X[c].mean()), int(Y[c].mean()), int(c.sum() * STEP ** 2), round(float(np.median(m[c] - g[c]))), round(float(np.median(h[c] - g[c])))))
    for v in sorted(rows, reverse=True)[:44]: print("  at", v[1:3], "m2", v[3], "model", v[4], "measured", v[5])
    im = np.full((*m.shape, 3), 235, np.uint8); t = np.clip(e / 20, -1, 1)[..., None]; col = np.where(t > 0, [40, 40, 220], [220, 110, 30]); im = np.where((b | (h - g > 8))[..., None], (200 * (1 - abs(t)) + col * abs(t)), im).astype(np.uint8); cv2.imwrite(str(ROOT / "output/diagnostics/city_shape.png"), im[::-1])
