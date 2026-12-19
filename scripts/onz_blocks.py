"""Batch inferred windows and roof details for the Warsaw context footprints."""
import math
from random import Random

import bpy


def finish(name, rgb, roughness):
    mat = bpy.data.materials.new("Blocks | " + name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = (*rgb, 1)
    return mat


def clear_roof(x, y, rings, radius):
    """Keep the equipment's enclosing circle inside the roof, clear of courtyards."""
    inside = False
    for ring in rings:
        for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
            dx, dy = c - a, d - b
            if (b > y) != (d > y) and x < a + (y - b) * dx / dy:
                inside = not inside
            length2 = dx * dx + dy * dy
            if length2:
                t = max(0, min(1, ((x-a)*dx + (y-b)*dy) / length2))
                if math.hypot(x-a-t*dx, y-b-t*dy) < radius:
                    return False
    return inside


class BlockDetails:
    # Bay pitch, glazed fraction across and up, depth of projecting sill.
    styles = [(3.1, .53, .54, .17), (3.6, .72, .52, .31),
              (2.65, .49, .63, .12), (2.15, .84, .71, .21)]

    def __init__(self, collection, mesh):
        self.collection = collection
        self.mesh = mesh
        self.materials = [
            finish("Blue glass", (.068, .102, .129), .29),
            finish("Sky glass", (.112, .166, .195), .25),
            finish("Shade", (.046, .063, .076), .36),
            finish("Blinds", (.23, .245, .24), .47),
            finish("Sills", (.50, .47, .415), .72),
            finish("Zinc", (.26, .28, .29), .52),
            finish("Roof vents", (.105, .118, .13), .7),
        ]
        self.verts, self.faces, self.slots = [], [], []
        self.panes = self.plants = self.walls = 0

    def flush(self):
        if not self.faces:
            return
        data = self.mesh(self.collection, "Blocks | Windows and roofs", self.verts,
                         self.faces, self.materials)
        data.polygons.foreach_set("material_index", self.slots)
        self.verts.clear()
        self.faces.clear()
        self.slots.clear()

    def panel(self, points, slot):
        i = len(self.verts)
        self.verts.extend(points)
        self.faces.append((i, i+1, i+2, i+3))
        self.slots.append(slot)

    def wall(self, fid, x, y, xx, yy, base, top, rows, pitch, apartment=None):
        length = math.hypot(xx-x, yy-y)
        if length < 5 or rows < 2:
            return False
        if len(self.faces) > 40000:
            self.flush()
        self.walls += 1
        u, v = (xx-x)/length, (yy-y)/length

        def point(s, offset, z):
            return x + u*s + v*offset, y + v*s - u*offset, z

        rng = Random(fid * 101 + round(x*17 + y*31))
        style = 3 if rows >= 15 else (fid * 37 % 11) % 4
        module, width, height, depth = self.styles[style]
        if apartment:
            module,width,height,lights=apartment
            style,depth=0,.18
        columns = max(1, round((length - .6) / module))
        if apartment:
            columns=max(1,math.floor((length-.6-width)/module)+1)
        step = (length - .6) / columns
        for row in range(rows):
            sill = base + (row + .24) * pitch
            head = sill + height * pitch
            if apartment:
                head=sill+min(height,pitch-.95)
            for col in range(columns):
                if apartment:
                    centre=length/2+(col-(columns-1)/2)*module
                    a,b=centre-width/2,centre+width/2
                    glass=rng.choice((0,0,0,1,1,2,3))
                    for j in range(lights):
                        l=a+j*width/lights+.035
                        r=a+(j+1)*width/lights-.035
                        self.panel([point(l,.06,sill),point(r,.06,sill),
                                    point(r,.06,head),point(l,.06,head)],glass)
                        self.panes+=1
                    self.panel([point(a,0,sill),point(a,depth,sill),
                                point(b,depth,sill),point(b,0,sill)],4)
                    continue
                centre = .3 + (col + .5) * step
                half = width * step / 2
                if style == 1 and col % 4 == 0:
                    half *= .61
                a, b = centre-half, centre+half
                glass = rng.choice((0, 0, 0, 1, 1, 2, 3) if style != 3 else (0, 1, 1, 1, 2))
                self.panel([point(a,.065,sill), point(b,.065,sill),
                            point(b,.065,head), point(a,.065,head)], glass)
                self.panes += 1
            if style in (1, 3) or row == rows-1 or (row == 0 and rows > 3):
                z = sill - .05
                self.panel([point(0,0,z), point(0,depth,z),
                            point(length,depth,z), point(length,0,z)], 4)
                self.panel([point(0,depth,z-.13), point(length,depth,z-.13),
                            point(length,depth,z), point(0,depth,z)], 5 if style == 3 else 4)
        self.panel([point(0,.09,top-.24), point(length,.09,top-.24),
                    point(length,.09,top), point(0,.09,top)], 5)
        return True

    def roof(self, fid, rings, top, rows):
        if rows < 4:
            return
        outline = rings[0]
        edges = sorted(zip(outline, outline[1:] + outline[:1]),
                       key=lambda pair: math.dist(*pair), reverse=True)
        for a, b in edges[:6]:
            length = math.dist(a, b)
            if length < 12:
                break
            u, v = (b[0]-a[0])/length, (b[1]-a[1])/length
            for side in (-1, 1):
                x = (a[0]+b[0])/2 - side*5*v
                y = (a[1]+b[1])/2 + side*5*u
                if not clear_roof(x, y, rings, 4.3):
                    continue

                def box(left, right, half, low, high, slot):
                    corners = [(x+u*s-v*t, y+v*s+u*t)
                               for s,t in [(left,-half),(right,-half),(right,half),(left,half)]]
                    lower = [(i,j,top+low) for i,j in corners]
                    upper = [(i,j,top+high) for i,j in corners]
                    self.panel(upper, slot)
                    for i in range(4):
                        self.panel([lower[i-1], lower[i], upper[i], upper[i-1]], slot)

                height = 1.15 + .21 * (fid % 5)
                box(-3.4, .8, 1.76, 0, height, 5)
                box(-3.5, .9, 1.84, height, height+.15, 4)
                box(1.3, 3.5, 1.2, 0, .85, 5)
                box(1.55, 3.25, .95, .85, .95, 6)
                self.plants += 1
                return
