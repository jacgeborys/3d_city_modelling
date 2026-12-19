"""Screen a local LiDAR crop for long slabs. Emit only photo-reviewed matches."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/"output/diagnostics"


def peak(samples, limits):
    # 5 cm histogram, zero padded for a fine frequency grid. Strength is
    # normalized so adding flights or points doesn't inflate the score.
    bins = np.rint(samples*20).astype(int)
    shift = min(0,bins.min())
    h = np.bincount(bins-shift)
    ft = np.fft.rfft(h, 65536)
    freq = np.fft.rfftfreq(65536, .05)
    ids = np.flatnonzero((freq >= 1/limits[1]) & (freq <= 1/limits[0]))
    k = ids[np.argmax(abs(ft[ids]))]
    period = 1/freq[k]
    phase = shift*.05-np.angle(ft[k])/(2*np.pi*freq[k])
    return period,float(abs(ft[k])/len(samples)),phase-round(phase/period)*period


def match_template(local,start,end,template,limits):
    """A missing strip is only useful if both sides repeat like a reviewed wall."""
    width = np.linalg.norm(end-start)
    u = (end-start)/width
    x,y = ((local[:,:2]-start) @ np.array([u,[u[1],-u[0]]]).T).T
    z = local[:,2]
    mask = (x>2)&(x<width-2)&(abs(y)<2.5)&(z>limits[0])&(z<limits[1])
    z,x = z[mask],x[mask]
    if len(z)<1200:
        raise ValueError("sparse template support")
    pitch,score,phase = peak(z,(2.5,3.3))
    if score<.42 or abs(pitch-template["pitch"])>.04:
        raise ValueError("no strong template repeat")
    hits = x[abs((z-phase+pitch/2)%pitch-pitch/2)<.5]
    # Test the gap independently of the bay count. Retain the outer survey
    # margins as plain returns rather than stretching the outer bays.
    sparse = np.flatnonzero(np.histogram(hits,bins=np.arange(0,width+1))[0]<5)
    runs = [a for a in np.split(sparse,np.where(np.diff(sparse)>1)[0]+1)
            if len(a)>=6 and a[0]>10 and a[-1]<width-10]
    if len(runs)!=1:
        raise ValueError("no unique internal gap")
    l,r = float(runs[0][0]),float(runs[0][-1]+1)
    if abs(l-template["wings"][0]["end"])>2 or abs(r-template["wings"][1]["start"])>3:
        raise ValueError("gap incompatible with template")
    wings = []
    for (a,b),ref in zip([(2.,l),(r,width-2)],template["wings"]):
        samples = hits[(hits>=a)&(hits<b)]
        n = round((b-a)/ref["metres"])
        if n!=ref["bays"] or len(samples)<150:
            raise ValueError("unsupported wing")
        amp = float(abs(np.exp(2j*np.pi*n*(samples-a)/(b-a)).mean()))
        if amp<.21 or min(np.histogram(samples,n,(a,b))[0])<15:
            raise ValueError("insufficient repeated bay support")
        wings.append(dict(start=a,end=b,bays=n,metres=(b-a)/n,strength=amp))
    return dict(pitch=pitch,phase=phase,score=score,points=len(z),wings=wings,
                method="template with sparse strip, recess inferred")


def fit(cloud, start, end, lower, upper):
    u = end-start
    width = np.linalg.norm(u)
    u /= width
    x,y = ((cloud[:,:2]-start) @ np.array([u,[u[1],-u[0]]]).T).T
    z = cloud[:,2]
    mask = (x>0)&(x<width)&(abs(y)<2.5)&(z>lower+.6)&(z<upper-.6)
    x,y,z = x[mask],y[mask],z[mask]
    if len(z)<1500:
        raise ValueError("sparse wall")
    pitch,score,phase = peak(z,(2.5,3.3))
    if score<.18:
        raise ValueError("weak vertical repeat")
    # Locate a set-back strip relative to a sloping line. Intervals without
    # point coverage are unknown, never taken as evidence for a recess.
    mid = np.arange(.25,width,.5)
    groups = np.floor(x*2).astype(int)
    med = np.array([np.median(y[groups==i]) if np.sum(groups==i)>=8 else np.nan
                    for i in range(len(mid))])
    keep = np.isfinite(med)
    if keep.mean()<.85:
        raise ValueError("poor horizontal coverage")
    for _ in range(3):
        baseline = np.polyval(np.polyfit(mid[keep],med[keep],1),mid)
        keep = abs(med-baseline)<.32
        if keep.mean()<.7:
            raise ValueError("irregular plane")
    recessed = np.flatnonzero(med<baseline-.38)
    runs = [a for a in np.split(recessed,np.where(np.diff(recessed)>1)[0]+1) if len(a)>=8]
    if len(runs)!=1:
        raise ValueError("ambiguous break")
    left,right = mid[runs[0][0]]-.25,mid[runs[0][-1]]+.25
    if min(left,width-right)<12 or right-left>14:
        raise ValueError("unsupported wing dimensions")
    bands = abs((z-phase+pitch/2)%pitch-pitch/2)<.32
    wings = []
    for a,b in [(0.,left),(right,width)]:
        hits = x[bands & (x>=a) & (x<b)]
        if len(hits)<200:
            raise ValueError("sparse wing")
        # Compare whole-number bay fits separately on the two wings.
        options = [(abs(np.exp(2j*np.pi*n*(hits-a)/(b-a)).mean()),n)
                   for n in range(2,20) if 4.5<(b-a)/n<8.6]
        strength,n = max(options,default=(0,0))
        if strength<.085:
            raise ValueError("weak horizontal repeat")
        wings.append(dict(start=a,end=b,bays=n,metres=(b-a)/n,strength=float(strength)))
    return dict(pitch=pitch,phase=phase,score=score,points=len(z),wings=wings)


def stack_top(walls, review, start, end, top):
    """Only join contiguous survey slices following the reviewed baseline."""
    for index in review.get("above", []):
        b,a,lo,hi = walls[index]
        if abs(lo-top)>.01 or max(np.linalg.norm(start-a),np.linalg.norm(end-b))>1.5:
            raise ValueError("disconnected upper slice")
        top = hi
    return top


def balcony_fit(local,start,end,review):
    # Look for a vertical repeat at the centre, then measure the opening
    # between the solid flanks using returns between the balcony fronts.
    width = np.linalg.norm(end-start)
    if not 17<width<21 or review["bays"]!=[2]:
        raise ValueError("unexpected balcony layout")
    u = (end-start)/width
    x,y = ((local[:,:2]-start) @ np.array([u,[u[1],-u[0]]]).T).T
    z = local[:,2]
    lo,hi = review["z_range"]
    wall = (x>0)&(x<width)&(abs(y)<1.25)&(z>lo)&(z<hi)
    centre = wall & (abs(x-width/2)<5)
    if centre.sum()<700:
        raise ValueError("sparse balcony returns")
    pitch,score,phase = peak(z[centre],(2.5,3.3))
    if score<.5:
        raise ValueError("weak balcony repeat")
    between = abs((z-phase+pitch/2)%pitch-pitch/2)>.72
    bins = np.arange(0,width,.5)
    counts,_ = np.histogram(x[wall & between],bins)
    mids = bins[:-1]+.25
    solid = counts>=max(6,np.median(counts[abs(mids-width/2)>5])*.35)
    left = mids[solid & (mids<width/2)]
    right = mids[solid & (mids>width/2)]
    if len(left)<6 or len(right)<6:
        raise ValueError("missing solid flanks")
    a,b = left[-1]+.25,right[0]-.25
    if not 8<=b-a<=10 or abs(a+b-width)>1:
        raise ValueError("unconfirmed central opening")
    hits = z[wall & (x>a)&(x<b)]
    first = phase+round((review["first_band"]-phase)/pitch)*pitch
    support = [int(np.sum(abs(hits-first-j*pitch)<.55)) for j in range(review["rows"])]
    if abs(first-review["first_band"])>.2 or min(support)<25:
        raise ValueError("unsupported balcony rows")
    return dict(pitch=pitch,phase=phase,score=score,points=len(hits),first=first,
                row_support=support,opening=[a,b],start=start.tolist(),end=end.tolist())


def main(path, check):
    spec = json.loads(path.read_text())
    box = json.loads((ROOT/spec["origin"]).read_text())
    cloud = np.loadtxt(D/spec["cloud"],delimiter=",",skiprows=1,usecols=(0,1,2))
    cloud -= [box["X"],box["Y"],box["z0"]]
    walls = json.loads((D/spec["walls"]).read_text())["walls"]
    # Index once per tile. Preserve unreviewed fits for group review.
    tree = cKDTree(cloud[:,:2])
    result = dict(faces={},candidates={},skipped={},source=spec)
    x0,y0,x1,y1 = spec["bounds"]
    for i,(b,a,lo,hi) in enumerate(walls):
        if not all(x0<=x<=x1 and y0<=y<=y1 for x,y in (a,b)):
            continue
        key = str(i)
        review = spec["review"].get(key,{})
        try:
            if spec.get("pattern")=="paired_balconies":
                if not review:
                    continue
                joint,outer,_,_ = walls[review["adjacent"]]
                if joint!=a or (outer,b)!=(review["start"],review["end"]) or not review["photo"]:
                    raise ValueError("broken or unreviewed face pair")
                start,end = np.array(outer),np.array(b)
                radius = np.hypot(np.linalg.norm(end-start)/2,2)
                local = cloud[tree.query_ball_point((start+end)/2,radius)]
                f = balcony_fit(local,start,end,review)
                f["quads"] = [walls[i],walls[review["adjacent"]]]
                result["faces"][key] = f
                print(i,"opening",f["opening"],"pitch",round(f["pitch"],3))
                continue
            start,end = np.array(a,float),np.array(b,float)
            top = stack_top(walls,review,start,end,hi)
            if top-lo<30 or not 70<=np.linalg.norm(end-start)<=100:
                continue
            radius = np.hypot(np.linalg.norm(end-start)/2,2.5)
            local = cloud[tree.query_ball_point((start+end)/2,radius)]
            if "template" in spec:
                ref = spec["template"]
                template = json.loads((D/ref["file"]).read_text())["faces"][ref["id"]]
                f = match_template(local,start,end,template,ref["z_range"])
            else:
                f = fit(local,start,end,*review.get("z_range",[lo,top]))
            if top!=hi:
                f["stack_top"] = top
            result["candidates"][key] = dict(f,start=a,end=b)
            print(i,json.dumps(f,default=float))
            if not review or not review.get("photo") or (a,b)!=(review["start"],review["end"]):
                raise ValueError("needs photo review or edge changed")
            if [w["bays"] for w in f["wings"]]!=review["bays"]:
                raise ValueError("count disagrees with review")
            first = f["phase"]+round((review["first_band"]-f["phase"])/f["pitch"])*f["pitch"]
            if abs(first-review["first_band"])>.25:
                raise ValueError("first band mismatch")
            # Require local returns all the way up, including above any step
            # where the main survey quad ends.
            u = (end-start)/np.linalg.norm(end-start)
            x,y = ((local[:,:2]-start) @ np.array([u,[u[1],-u[0]]]).T).T
            heights = local[(x>0)&(x<np.linalg.norm(end-start))&(abs(y)<2.5),2]
            counts = [int(np.sum(abs(heights-first-j*f["pitch"])<.5)) for j in range(review["rows"])]
            if not counts or min(counts)<50:
                raise ValueError("unsupported rows")
            f["row_support"] = counts
            f.update(first=first,lower=lo,upper=hi)
            result["faces"][key] = f
        except ValueError as exc:
            result["skipped"][key] = str(exc)
    print(len(cloud),"returns",len(result["faces"]),"accepted",result["skipped"])
    missing = spec["review"].keys()-result["faces"].keys()
    if missing or not result["faces"]:
        raise ValueError("Missing reviewed walls: "+str(sorted(missing)))
    if not check:
        with (D/spec["fit"]).open("x") as stream:
            json.dump(result,stream,indent=2)


if __name__=="__main__":
    main(Path(sys.argv[1]),"--check" in sys.argv)
