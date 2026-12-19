"""Positions from Warsaw_day_streets.jpg. Parking runs and colours estimated."""
from pathlib import Path
import os,random,math
import numpy as np
import blender_cars

def build(scene):
    root=Path(__file__).resolve().parents[1]
    ground=np.load(root/'data/work/onz/dtm_1m.npy')
    rng=random.Random(214)
    cars=[]
    def car(u,v,angle,tone=None,length=None):
        x,y=(u-560)/2,(520-v)/2
        z=float(ground[round(y+350),round(x+350)])
        rgb=tone or rng.choice([(.18,.21,.23),(.4,.42,.45),(.68,.69,.7),(.91,.91,.89),(.19,.26,.34),(.31,.3,.28)])
        cars.append(dict(x=x,y=y,z=z+.025,hd=math.radians(angle),L=length or rng.uniform(4.05,4.85),
                         W=rng.uniform(1.71,1.9),rgb=rgb))
    for angle,points in [
        (20,[(31,678),(57,671),(78,670),(86,660),(121,656),(125,649),(177,635),(218,609),(250,610),(297,592),(425,599),(859,393),(958,384),(1005,360),(1050,352)]),
        (-72,[(468,144),(492,241),(443,407),(673,601),(679,618),(685,630),(691,647),(699,670),(705,688),(710,733),(744,791),(756,801),(761,811),(765,821),(770,836)]),
        (108,[(678,644),(674,634),(671,620),(666,607),(685,665),(692,689),(698,701)]),
        (90,[(506,423),(511,511),(517,510)]),(42,[(518,486),(520,471),(538,472)]),
        (18,[(557,447),(567,458),(583,578),(599,566)]),(35,[(625,558),(626,568),(677,490)]),
        (-12,[(526,592),(543,594),(558,597)]),(-52,[(589,618),(572,609),(617,620)])]:
        for u,v in points:
            car(u,v,angle)
    for u,v,U,V,count,angle in [
        (504,32,525,113,15,-16),(1007,125,1039,204,15,16),
        (1037,145,1072,231,16,-20),(1066,133,1095,206,14,-18),
        (21,222,77,206,11,-73),(11,273,20,301,6,16),
        (283,702,338,681,11,-69),(330,707,346,702,4,-69),
        (422,868,591,821,17,15),(813,807,1008,731,19,21),
        (777,759,829,739,10,-70),(131,793,177,773,9,-45),
        (22,830,79,808,11,-46),(49,508,67,548,8,18),
        (320,750,308,778,6,-23),(302,849,290,892,8,-20),
        (743,414,845,385,19,-49),(130,349,199,331,8,16)]:
        for i in range(count):
            if rng.random()<.14:
                continue
            t=i/(count-1)
            car(u+(U-u)*t,v+(V-v)*t,angle+rng.uniform(-4,4),
                (.68,.12,.08) if rng.random()<.06 else None)
    os.environ["PRAGA"]="1"
    scene["Estimated cars"]=blender_cars.place(cars)
    print("Details",len(cars),"cars",flush=True)
