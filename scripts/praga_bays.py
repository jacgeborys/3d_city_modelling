"""Photo-reviewed balcony families in zol. Use LiDAR stack centres and vertical spacing."""
import numpy as np
from random import Random
from blender_facades import Builder, photo2albedo

# Review list refers to a particular footprint revision. Require position and
# measured repetition as well as an approved motif before replacing any wall.
FAMILIES = [
    ((-29.72,99.59),"pairs",19.3),
    ((45.76,51.21),"open",16.7),
    ((-15.02,127.56),"open",16.7)
]


def fit(rec):
    if rec.get("vis",0)<.65:
        return None
    for origin,kind,spacing in FAMILIES:
        if np.linalg.norm(np.subtract(rec["p"][0],origin))>.1:
            continue
        stacks=sorted((.5*(s[0]+s[1]),s[1]-s[0],s[5]) for s in rec["balconies"]
                      if len(s)>5 and len(s[5])>=2 and 3.4<s[1]-s[0]<6)
        if len(stacks)<2:
            return None
        centres,widths,levels=zip(*stacks)
        pitch=float(np.median(np.diff(centres)))
        if abs(pitch-spacing)>1.25 or max(abs(np.diff(centres)-pitch))>1.3:
            return None
        gaps=np.concatenate([np.diff(l) for l in levels])
        valid=gaps[(gaps>2.54)&(gaps<3.42)]
        if len(valid)<3:
            return None
        return kind,centres,float(np.median(widths)),float(np.median(valid))


def build(P,rec,za,zt,pattern):
    kind,centres,width,step=pattern
    paired=kind=="pairs"
    L=rec["L"]
    b=Builder()
    wall=photo2albedo(max(rec["bands"],key=lambda band:band[1]-band[0])[2])
    stone=tuple(.69*c for c in wall)
    ledge=tuple(.97*c for c in wall)
    metal=(.076,.077,.068)
    rng=Random(rec["bid"])
    def rect(a,c,low,high,d=0,mi=0,rgb=wall):
        if c-a>.001 and high-low>.001:
            b.quad([P(a,low,d),P(c,low,d),P(c,high,d),P(a,high,d)],mi,rgb,rng.random())
    def front(a,c,fl,dep):
        tint=rng.choice([(.37,.32,.24),(.22,.26,.27),(.24,.25,.185),(.38,.37,.31)])
        b.box(P,a,c,fl-.145,fl,-.02,dep,4,ledge)
        for t in (a,c-.042):
            b.box(P,t,t+.042,fl+.04,fl+.91,0,dep,4,tint)
            b.box(P,t,t+.042,fl+1,fl+1.052,0,dep,4,metal)
        rect(a,c,fl+.065,fl+.873,-dep,4,tint)
        for x in np.linspace(a+.02,c-.02,7):
            rect(x-.018,x+.018,fl,fl+1,-dep-.009,4,metal)
        b.box(P,a,c,fl+1,fl+1.055,dep-.032,dep+.025,4,metal)
        b.nbal+=1
    # Motifs are measured once on the reference images. Anchors are fitted anew.
    bays=[(x,width,"stack") for x in centres]
    if paired:
        for x,y in zip(centres,centres[1:]):
            bays.extend([((x+y)/2+delta,3.54,"recess") for delta in (-2.03,2.03)])
        for c in centres:
            bays.extend([(c-3.45,1.4,"pane"),(c+3.45,1.4,"pane")])
        for x in (centres[0]-6.4,centres[0]-9.35,centres[-1]+6.45,centres[-1]+9.32):
            bays.append((x,1.43,"pane"))
    else:
        for c in centres:
            for delta in (4.38,7.88,10.42,14.01):
                bays.append((c+delta,1.54 if delta in (4.38,14.01) else 1.21,"pane"))
        if centres[0]>13:
            for x in (1.7,5.2,8.75,11.86,14.13):
                bays.append((x,1.36,"pane"))
    spans=[]
    for x,w,k in sorted(bays):
        a,c=max(.17,x-w/2),min(L-.17,x+w/2)
        # A proposed filler window must never displace a measured balcony stack.
        if k=="pane" and any(abs(x-anchor)<.5*(width+w)+.15 for anchor in centres):
            continue
        if c-a<.8 or (spans and spans[-1][1]>a-.14):
            continue
        spans.append((a,c,k))
    assert sum(k=="stack" for _,_,k in spans)==len(centres)
    floor=rec["zb"]+(4.05 if paired else 2.37)
    levels=6 if paired else 4
    floor=min(floor,zt-step*levels-.18)
    bottom=rec["zb"]+.08
    rect(0,L,za,bottom,0,0,stone)
    for i in range(-1,levels):
        fl=bottom if i<0 else floor+i*step
        hi=floor if i<0 else fl+step
        last=0
        for a,c,k in spans:
            colour=stone if i<0 else wall
            rect(last,a,fl,hi,0,0,colour)
            last=c
            deep=k=="recess" and i>=0
            stack=k=="stack" and i>=0
            lo=fl+(.03 if deep or stack or (i<0 and k=="stack") else .82)
            top=min(hi-.2,fl+(2.64 if deep else 2.32))
            if i<0 and k=="stack":
                mid=(a+c)*.5
                rect(a,mid-.94,fl,hi,0,0,colour)
                rect(mid+.94,c,fl,hi,0,0,colour)
                a,c=mid-.94,mid+.94
                b.box(P,a-.25,c+.25,top+.02,top+.14,.01,1.31,4,metal)
            rect(a,c,fl,lo,0,0,colour)
            rect(a,c,top,hi,0,0,colour)
            dep=1.38 if deep else .19
            for x in (a,c):
                b.quad([P(x,lo),P(x,top),P(x,top,dep),P(x,lo,dep)],0,stone)
            for z in (lo,top):
                b.quad([P(a,z),P(c,z),P(c,z,dep),P(a,z,dep)],0,stone)
            rect(a,c,lo,top,dep,1)
            panes=4 if c-a>3 else 2
            for x in np.linspace(a+.036,c-.036,panes+1):
                rect(x-.036,x+.036,lo,top,dep-.032,2)
            for z in (lo,top-.074):
                rect(a,c,z,z+.074,dep-.034,2)
            if rng.random()<.28:
                rect(a,c,top-rng.uniform(.25,1.15),top-.08,dep-.018,4,(.46,.41,.35))
            if stack:
                front(a,c,fl,1.26 if paired else .86)
            if deep:
                front(a,c,fl,.044)
            b.nwin+=1
        rect(last,L,fl,hi,0,0,stone if i<0 else wall)
        b.box(P,0,L,hi-.148,hi,-.012,.11,4,ledge)
    rect(0,L,floor+levels*step,zt)
    b.box(P,0,L,zt-.21,zt+.09,-.18,.09,4,stone)
    ob=b.finish("Praga | %s %d"%(kind,rec["bid"]))
    ob["source"]="LiDAR anchors, hand-reviewed MGGP AERO 2022 motif. Estimated openings and street entrances."
    print("Bay fit",rec["bid"],kind,len(centres),"stacks, storeys",round(step,2),"m",b.nbal,"balconies")
    return b.nwin,b.nbal
