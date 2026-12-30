"""Teatr Wielki trial, in memory. Call build(False) for an isolated preview.

Local x follows the theatre frontage eastwards, y points out towards the square.
The decorative orders, glazing bars and stylised bronze group are inferred.
"""
import math
import numpy as np
from city_street import Kit, simple

ANGLE = math.radians(36.3)
ORIGIN = (790.,1220.,-3.89)
C, S = math.cos(ANGLE), math.sin(ANGLE)


def world(x,y,z):
    return (790+C*x-S*y, 1220+S*x+C*y, ORIGIN[2]+z)


def shot(view='front'):
    if view == 'rear':
        return world(-140,-290,142), world(0,-60,18), 45
    return world(59,190,93), world(0,-23,14), 40


PALETTE = {
    'wall': ((.54, .494, .403), .85),
    'stone': ((.635, .60, .514), .78),
    'base': ((.315, .29, .26), .9),
    'trim': ((.72, .68, .59), .8),
    'shade': ((.24, .208, .17), .85),
    'bronze': ((.06, .089, .079), .49, .43),
    'frame': ((.096, .075, .059), .53),
    'pane': ((.059, .08, .091), .2, .27),
    'roof': ((.18, .185, .19), .75, .1),
    'copper': ((.083, .099, .079), .72, .12),
    'verdigris': ((.154, .221, .17), .74, .11),
    'aged': ((.18, .171, .148), .78, .08),
    'zinc': ((.29, .31, .315), .53, .25),
}


class Theatre(Kit):
    def slab(self, x, y, w, d, z0, z1, material='wall'):
        self.box((x, y, z0), (w, d, z1 - z0), material)

    def column(self, x, y, z, top, r):
        # Stepped plinth, torus, shaft with entasis, neck, echinus, abacus.
        self.slab(x, y, r*2.7, r*2.7, z, z+.22, 'stone')
        profile = [(z+.22, 1.26), (z+.32, 1.26), (z+.4, 1.09),
                   (z+.48, 1.14), (z+.55, 1), (z+(top-z)*.32, .978),
                   (top-.74, .83), (top-.68, .94), (top-.62, .83),
                   (top-.5, .83), (top-.29, 1.2), (top-.2, 1.21)]
        self.loft([(x,y,h,r*s,r*s) for h,s in profile], 'stone', 20)
        self.slab(x, y, r*2.6, r*2.6, top-.2, top, 'trim')

    def extrude(self, outline, y, depth, material):
        n = len(outline)
        v = [(x,j,z) for j in (y-depth*.5, y+depth*.5) for x,z in outline]
        f = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
        f.extend((i, i+n, (i+1)%n+n, (i+1)%n) for i in range(n))
        self.add(v, f, material)

    def window(self, x, y, w, lo, hi, side=1):
        self.slab(x, y, w+.36, .22, lo-.1, hi+.2, 'stone')
        self.slab(x, y+side*.12, w, .08, lo, hi, 'frame')
        self.slab(x, y+side*.17, w-.18, .04, lo+.1, hi-.1, 'pane')
        self.slab(x, y+side*.2, .078, .05, lo, hi, 'frame')
        self.slab(x, y+side*.2, w, .05, hi-.84, hi-.76, 'frame')
        self.slab(x, y+side*.12, w+.5, .4, lo-.19, lo, 'trim')

    def volume(self, p, top, base=-1., parapet=.36, material='wall'):
        # Counter-clockwise perimeter, metal coping, recessed flat roof.
        n = len(p)
        if sum(x*v-y*u for (x,y),(u,v) in zip(p,p[1:]+p[:1])) < 0:
            p = p[::-1]
        v = [(x,y,h) for h in (base,top) for x,y in p]
        self.add(v, [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)], material)
        self.add(v[n:], [tuple(range(n))], 'roof')
        for (x,y),(u,v) in zip(p,p[1:]+p[:1]):
            self.box(((x+u)*.5,(y+v)*.5,top), (math.hypot(u-x,v-y)+.13,.37,parapet),
                     'zinc', math.atan2(v-y,u-x))

    def massing(self):
        # Nested roof plateaux from the 0.5 m height grid. Keep the east light well open.
        self.volume([(-48,-75),(-46,-135),(55,-131),(53,-71)], 21.3)
        self.volume([(-86,-15),(-66,-78),(-47,-77),(-47,-23)], 17.4)
        self.volume([(-75,-25),(-59,-76),(-46,-76),(-46,-23)], 20.7)
        self.volume([(-47,-14),(32,-14),(32,-76),(-49,-76)], 21.5)
        self.volume([(31,-16),(44,-17),(45,-52),(68,-50),(74,-18),(84,-18),
                     (71,-74),(31,-76)], 18.3)
        self.volume([(31,-53),(53,-52),(53,-73),(31,-74)], 22.6)
        self.volume([(-47,-24),(-13,-21),(-13,-44),(-47,-45)], 27, 21.)
        self.volume([(-24,-36),(27,-34),(28,-72),(-23,-74)], 30.7, 21.)
        rear = [(-37,-71),(-36,-127),(-27,-127),(-15,-122),(-4,-120),
                (8,-119),(19,-120),(34,-124),(44,-124),(43,-69)]
        self.volume(rear, 27.9, 20.9)
        self.volume([(-37,-71),(-36,-127), *rear[2:9], (43,-69),
                     (38,-69),(38,-103),(29,-103),(29,-69),(-21,-70),
                     (-21,-104),(-31,-104),(-31,-71)], 32.25, 27.8)
        for x in np.linspace(-13,21,11):
            self.slab(x,-111,.35,12.7,32.2,32.86,'shade')
        # Semicircular inset panel on the fly tower.
        self.extrude([(3.9+7.3*math.cos(a),32.25+9.4*math.sin(a))
                      for a in np.linspace(0,math.pi,28)],-101.76,.86,'base')
        self.extrude([(3.9+6.6*math.cos(a),32.25+8.65*math.sin(a))
                      for a in np.linspace(0,math.pi,28)],-102.26,.28,'shade')
        self.volume([(-17,-69),(23,-67.5),(24,-101),(-16,-102)], 46.35, 32., .7, 'stone')
        # Front ridge and short cross roof.
        self.volume([(-16,14),(16,14),(16,-36),(-16,-36)], 27.7, 12.)
        for side in (-1,1):
            v = [(0,14,31.5), (0,-19,31.5), (16*side,-19,27.7), (16*side,14,27.7)]
            self.add(v, [(0,1,2,3) if side==1 else (3,2,1,0)], 'copper')
            self.add([v[0],v[3],(0,14,27.7)], [(0,1,2) if side==1 else (2,1,0)],'stone')
        self.volume([(-16,-18),(16,-18),(16,-36),(-16,-36)],33.3,27.)
        # Ring corners stay aligned with the block beneath the cross roof.
        rings = [(dx*w,-27+dy*d,z) for w,d,z in [(16.2,9.2,33.25),(6.,2.8,35.6)]
                 for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        self.add(rings, [(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
                 + [(4,5,6,7)], 'copper')
        self.slab(0,-27,11,4.6,35.4,37.1,'roof')
        self.slab(0,-27,11.4,5,37,37.3,'zinc')
        self.loft([(3,-51,30.5,18.6,16),(3,-51,31.5,18.6,16),
                   (3,-51,33.8,15.8,13.7),(3,-51,35.5,10,8.7),(3,-51,36.2,2,2)],'copper',56)
        # Measured roof returns, with inferred caps and ventilation grilles.
        import json
        from pathlib import Path
        path = Path(__file__).resolve().parents[1]/'output/audit48/teatr.json'
        if path.exists():
            for x,y,z,w,d,h in json.loads(path.read_text()):
                self.slab(x,y,w,d,z-.15,z+h,'zinc')
                self.slab(x,y,w+.12,d+.12,z+h,z+h+.11,'base')
                if min(w,d)>1.4:
                    for yy in np.arange(y-.4*d,y+.41*d,.32):
                        self.slab(x,yy,w*.8,.15,z+h+.11,z+h+.2,'shade')
        # Attic, cornice and stone relief facing the rear street.
        for z,w in [(32.3,.52),(33.15,.22),(44.9,.45),(45.85,.54)]:
            self.slab(4,-101.57,40.5,1.9,z,z+w,'trim')
        for x in (-13,-10,-7,15,18,21):
            self.window(x,-102.1+(x+16)*.025,1.36,35,39.8,-1)
        for side in (-1,1):
            for z in (32.7,44.9,45.85):
                self.slab(3.55+side*20,-85,1.48,33.3,z,z+.43,'trim')
        # Horizontal mouldings follow the two projecting service wings.
        for a,b in [((-37,-71),(-36,-127)),((44,-124),(43,-69))]:
            dx,dy=b[0]-a[0],b[1]-a[1]
            for z in (22.1,27.56,31.65):
                self.box(((a[0]+b[0])/2,(a[1]+b[1])/2,z),
                         (math.hypot(dx,dy),.86,.42),'trim',math.atan2(dy,dx))
            for t in np.linspace(.035,.965,17):
                self.slab(a[0]+dx*t,a[1]+dy*t,.71,.42,22.4,27.56,'stone')
        for x in np.linspace(-40,50,24):
            self.window(x,-135.02+(x+46)*4/101,1.48,17.92,19.65,-1)
        for x in np.linspace(-32,40,9):
            self.slab(x,-129.3+(x+32)*.031,1.1,1.68,21.3,22.17,'base')
        for z in (22.,27.4,31.8):
            for a,b in zip(rear[1:8],rear[2:9]):
                dx,dy=b[0]-a[0],b[1]-a[1]
                self.box(((a[0]+b[0])/2,(a[1]+b[1])/2,z),
                         (math.hypot(dx,dy)+.28,.88,.36),'trim',math.atan2(dy,dx))
        for x in np.linspace(-16.8,22.8,11):
            self.slab(x,-69+(x+17)*.0375,.37,.45,32,46.2,'base')
            self.slab(x+1,-102+(x+17)*.025,.37,.45,42 if abs(x-3)<8 else 32,46.2,'base')
        for i in range(10):
            for x in (-17,23):
                self.slab(x+i/9,-69-3.66*i+(x+17)*.0375,.48,.35,32,46.2,'base')

    def rotate_since(self, first, x, y, angle):
        c, s = math.cos(angle), math.sin(angle)
        for v in self.v[first:]:
            v[:,:2] = v[:,:2] @ np.array([[c,s],[-s,c]]) + (x,y)

    def wing(self, side):
        first = len(self.v)
        centre = side * 31.7
        self.slab(centre,-10.75,63.4,15.5,-1,17.3)
        self.slab(centre,-9.25,63.4,18.5,6.65,17.45)
        self.slab(centre,-9.25,64,19,17.4,17.85,'verdigris' if side>0 else 'aged')
        for z,d,h in [(6.55,.62,.44),(7.2,.36,.25),(8.2,.46,.38),
                      (13.6,.19,.16),(16.6,.29,.26),(17.12,.52,.36)]:
            self.slab(centre,0,63.6,d*2,z,z+h,'trim')
        self.slab(centre,-1.8,63.4,4.4,-.4,.28,'base')
        self.slab(centre,0,21.6,.68,17.72,18.75,'stone')
        self.slab(centre,0,21.9,.81,18.75,18.91,'copper')
        for i in range(21):
            x = side*(i+.5)*63.4/21
            self.window(x,0,1.48,8.95,13.05)
            self.window(x,0,1.33,14.25,15.98)
            self.window(x,-3,1.88,.35,5.75)
            self.slab(x,.09,2.1,.42,13.15,13.38,'trim')
        for x in np.linspace(.35,63,22):
            self.column(side*x,-.39,.28,6.55,.405)
        for x in np.linspace(63.4/3,63.4*2/3,8):
            self.slab(side*x,0,.53,.74,8.48,16.7,'stone')
        for x in np.linspace(6,56,6):
            self.slab(side*x,-10,1.3,1.53,17.74,18.86,'base')
            self.slab(side*x,-10,1.5,1.72,18.86,19.1,'zinc')
        self.street((side*63.4,-9.25+side*9.25),
                    (side*63.4,-9.25-side*9.25),17.45,5)
        self.rotate_since(first, 20.25*side, 2 if side>0 else 1.65,
                          math.radians(-1.1 if side>0 else 3.8))

    def portico(self):
        self.slab(0,-5,42.4,31,-1,21.5)
        self.slab(0,6.5,42.4,16,0,6.68,'stone')
        for s in (-1,1):
            self.slab(s*17.35,12.3,7.7,4.2,6,21.9)
            for x in (14.8,17.35,19.9):
                self.window(s*x,14.4,1.36,8,16.75)
                self.window(s*x,14.5,1.82,.38,5.95)
            for x in (13.9,16.1,18.6,20.8):
                self.slab(s*x,14.62,.65,.7,7.28,17.72,'stone')
            self.slab(s*17.3,14.7,8.1,1.2,17.65,18,'trim')
            self.slab(s*17.3,14.7,8.1,1.2,20.6,21.1,'trim')
        for x in np.linspace(-11.25,11.25,7):
            self.window(x,10.5,2.55,7.4,16.6)
            self.window(x,14.5,2.21,.35,5.35)
        self.slab(0,15.6,28,6.6,6.47,7.17,'base')
        for x in np.linspace(-12.95,12.95,10):
            self.column(x,17.54,7.17,18.05,.67)
            self.slab(x,17.54,1.58,1.58,17.4,18.05,'shade')
            self.column(x,17.54,.27,6.5,.51)
        for x in np.linspace(-6.48,6.48,4):
            self.column(x,23.12,.31,6.46,.65)
        self.slab(0,20.9,15.1,7,6.41,7.15,'base')
        self.slab(0,20.9,15.65,7.4,6.96,7.31,'trim')
        self.slab(0,20.9,15.02,6.94,7.3,7.37,'roof')
        self.slab(0,19.35,28.4,11,-.4,.33,'base')
        for z,h,w,d,m in ((18,.34,28.6,8.85,'trim'),(18.34,1.95,28,8.35,'stone'),
                          (20.29,.43,29,9.3,'trim'),(20.72,.7,28.5,9,'base'),
                          (21.42,.34,29.3,9.62,'trim'),(21.76,.14,28.7,9,'roof')):
            self.slab(0,14.6,w,d,z,z+h,m)
        for x in np.linspace(-13.8,13.8,66):
            self.slab(x,18.95,.23,.47,20.07,20.31,'stone')
        for x in np.linspace(-10.8,10.8,7):
            self.window(x,14,2.05,22.2,26.55)
        self.extrude([(-16.4,27.4),(16.4,27.4),(0,31.56)],14.12,.62,'stone')
        self.extrude([(-13.6,27.95),(13.6,27.95),(0,31.1)],14.46,.13,'base')
        self.slab(0,14,33,1.35,27.16,27.67,'trim')

    def bronze_group(self):
        self.slab(0,17,8,3.8,21.82,22.26,'base')
        for x in (-2.61,-.87,.87,2.61):
            self.loft([(x,17,23,.32,.94),(x,17,23.53,.61,1.33),
                       (x,17,24.1,.38,1.08)],'bronze')
            self.tube([(x,17.62,23.5),(x,18.1,24.94),(x,18.85,24.6)],
                      [.58,.39,.25],'bronze')
            for d in (-1,1):
                for s in (-1,1):
                    self.tube([(x+d*.37,17+s*.75,23.62),(x+d*.44,17+s,22.91),
                               (x+d*.41,17+s*1.25,22.22)],[.25,.16,.12],'bronze')
        self.tube([(0,15.77,22.3),(0,15.77,24.95),(0,15.77,25.89)],[.67,.46,.25],'bronze')
        self.tube([(-1.5,16,25.7),(0,15.77,24.8),(1.6,16,25.6)],.15,'bronze')

    def street(self, a, b, top, count):
        start = len(self.v)
        dx,dy = b[0]-a[0], b[1]-a[1]
        w = math.hypot(dx,dy)
        for x in (np.arange(count)+.5)*w/count:
            for lo,hi in ((1.2,5.1),(8.2,12.3),(13.7,16.3)):
                self.window(x,0,1.62,lo,hi)
            self.slab(x-w/count*.5,0,.53,.6,0,top-.9,'stone')
        for z in (6.4,7.45,top-1.):
            self.slab(w*.5,0,w,.95,z,z+.43,'trim')
        self.rotate_since(start,*a,math.atan2(dy,dx))


def build(clear=True):
    if clear:
        import city_towers5 as t
        outline = [(-46,-136),(56,-132),(54,-75),(72,-74),(85,-18),(85,1),
                   (22,3),(22,20),(9,20),(9,25),(-9,25),(-9,20),(-23,20),
                   (-23,3),(-87,-1),(-87,-16),(-67,-79),(-49,-79)]
        t.SITES.clear()
        t.zones_out(135683)
        t.SITES.append((np.array([world(x,y,0)[:2] for x,y in outline]),55))
        t.clear_all()
    k = Theatre()
    k.massing()
    for side in (-1,1):
        k.wing(side)
    # A weathered copper roof wraps around the courtyard wing.
    k.add([(74,-18,18.75),(84,-18,18.75),(71,-74,18.75),(67,-50,18.75)],
          [(3,2,1,0)],'verdigris')
    k.portico()
    k.bronze_group()
    for a,b,h,n in [((55,-131),(-46,-135),21.3,25),((-46,-135),(-48,-78),21.3,15),
                    ((-47,-77),(-66,-78),17.4,5),((71,-74),(53,-75),18.3,5),
                    ((53,-74),(55,-131),21.3,15),((-66,-78),(-86,-15),17.4,18),
                    ((84,-18),(71,-74),18.3,16),((44,-17),(45,-52),18.3,9),
                    ((68,-50),(74,-18),18.3,8),((45,-52),(68,-50),18.3,6)]:
        k.street(a,b,h,n)
    mats = {m: simple('Teatr | '+m,*PALETTE[m]) for m in k.m}
    ob = k.mesh('LM | Teatr Wielki trial',mats)
    ob.location = ORIGIN
    ob.rotation_euler.z = ANGLE
    print('Teatr Wielki', len(k.f), 'faces',flush=True)
    return ob
