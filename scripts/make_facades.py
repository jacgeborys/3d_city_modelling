# facades.json -> data/work/onz/tex/<id>.jpg (photo crop) + facades_resolved.json (A,B,z0,z1, homography (t metres,z)->crop UV)
import json, numpy as np, cv2
W='D:/QGIS/flight_animation/data/work/'
fac=json.load(open('D:/QGIS/flight_animation/scripts/facades.json')); out=[]; cache={}
for f in fac:
    q=np.array(f['quad'],float); m=60
    u0,v0=int(q[:,0].min())-m,int(q[:,1].min())-m; u1,v1=int(q[:,0].max())+m,int(q[:,1].max())+m
    if f['view'] not in cache: cache[f['view']]=cv2.imread(W+f"obl2022/{f['view']}.jpeg")
    crop=cache[f['view']][v0:v1,u0:u1]; cv2.imwrite(W+f"onz/tex/{f['id']}.jpg",crop,[cv2.IMWRITE_JPEG_QUALITY,92])
    A=np.array(f['A']); B=np.array(f['B']); L=float(np.linalg.norm(B-A))
    src=np.float32([[0,f['z1']],[L,f['z1']],[L,f['z0']],[0,f['z0']]])             # (t,z) of TL,TR,BR,BL
    dst=np.float32([[(u-u0)/crop.shape[1],1-(v-v0)/crop.shape[0]] for u,v in q])  # blender UV (v up)
    H=cv2.getPerspectiveTransform(src,dst)
    out.append(dict(id=f['id'],A=f['A'],B=f['B'],L=L,z0=f['z0'],z1=f['z1'],H=H.tolist(),tex=W+f"onz/tex/{f['id']}.jpg",cam_dir=f.get('cam_dir',[-0.91,0.42])))
    print(f['id'],'len %.1f m'%L,'crop',crop.shape[1],'x',crop.shape[0])
json.dump(out,open(W+'onz/facades_resolved.json','w'))
