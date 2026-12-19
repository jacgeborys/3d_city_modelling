"""Aerial Palace silhouette fitted to the 2025 Warsaw_Centre_palace point crop."""
import math

import bpy


def build_palace(collection, mesh):
    vertices, faces, slots = [], [], []
    materials = []
    for name, color in [
        ("Limestone", (.52, .45, .35)), ("Trim", (.71, .64, .50)),
        ("Glazing", (.072, .085, .094)), ("Metal", (.14, .17, .17)),
        ("Clock", (.89, .82, .67)),
    ]:
        material = bpy.data.materials.new("Palace | " + name)
        material.diffuse_color = (*color, 1)
        material.use_nodes = True
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Roughness"].default_value = .35 if name == "Glazing" else .76
        materials.append(material)

    def solid(bottom, top, slot):
        start = len(vertices)
        vertices.extend(bottom + top)
        count = len(bottom)
        lower = list(range(start, start + count))
        upper = [i + count for i in lower]
        faces.extend([lower[::-1], upper])
        for i in range(count):
            faces.append((lower[i-1], lower[i], upper[i], upper[i-1]))
        slots.extend([slot] * (count + 2))

    def box(width, depth, low, high, slot=0, x=0, y=0):
        corners = [(x + a * width / 2, y + b * depth / 2)
                   for a, b in [(-1,-1), (1,-1), (1,1), (-1,1)]]
        solid([(u, v, low) for u, v in corners], [(u, v, high) for u, v in corners], slot)

    # Widths and setbacks follow the return envelope. Bays and cornices are inferred.
    for width, depth, low, high, rows in [
        (62, 69, 26, 68, 10), (51, 56, 68, 75, 1),
        (37, 38, 75, 132, 15), (40, 40, 132, 139, 1),
        (29, 29, 139, 144, 1), (20, 20, 144, 154, 2),
        (17, 17, 154, 168, 1), (13, 13, 168, 176, 1),
    ]:
        box(width, depth, low, high - .8)
        box(width + 1.6, depth + 1.6, high - 1.15, high, 1)
        pitch = (high - low - 1) / rows
        for side in (-1, 1):
            for axis, span, cross in [(0, width, depth), (1, depth, width)]:
                def detail(offset, size, z1, z2, slot, thickness):
                    edge = side * cross / 2
                    if axis:
                        box(thickness, size, z1, z2, slot, edge, offset)
                    else:
                        box(size, thickness, z1, z2, slot, offset, edge)

                if low == 154:
                    for radius, distance, slot in [(3.9, .15, 3), (3.45, .25, 4)]:
                        def disc(d):
                            points = []
                            for i in range(32):
                                angle = math.tau * i / 32
                                u, v = radius * math.cos(angle), side * (cross / 2 + d)
                                points.append((v, u, 161 + radius * math.sin(angle)) if axis
                                              else (u, v, 161 + radius * math.sin(angle)))
                            return points if (axis == 1) == (side == 1) else points[::-1]
                        solid(disc(0), disc(distance), slot)
                    detail(0, .35, 161, 163.8, 3, .7)
                    detail(1, 2, 160.7, 161.1, 3, .7)
                    continue
                bays = round((span - 3) / 2.85)
                step = (span - 3) / bays
                for bay in range(bays):
                    offset = (bay + .5 - bays / 2) * step
                    for row in range(rows):
                        z = low + row * pitch
                        detail(offset, step * .56, z + pitch * .19, z + pitch * .85, 2, .24)
                    if bay % 2 == 0:
                        detail(offset - step / 2, .58, low, high - 1, 1, 1.15)

    def ring(radius, z):
        return [(radius * math.cos(i * math.tau / 16),
                 radius * math.sin(i * math.tau / 16), z) for i in range(16)]

    for low, high, base, tip in [(176, 185, 7, 5), (185, 197, 5, 2.1),
                                 (197, 214, 2.1, 1.4), (214, 238.62, 1.4, .18)]:
        solid(ring(base, low), ring(tip, high), 3)
    data = mesh(collection, "Warsaw | Palace of Culture", vertices, faces, materials)
    data.polygons.foreach_set("material_index", slots)
    obj = collection.objects[data.name]
    obj.location = (555.7, -129.4, 0)
    obj.rotation_euler.z = math.radians(21.25)
    obj["Source"] = "2025 LiDAR envelope. Approximate setbacks, clock, cornices and windows."
