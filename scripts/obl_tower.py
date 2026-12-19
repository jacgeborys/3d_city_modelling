# usage: obl_tower.py KEY   fit local affine camera for one tower face set (from facade_pts.json), save to data/work/onz/facade_KEY.json, write check overlay
import sys, json, numpy as np, cv2
W='D:/QGIS/flight_animation/data/work/'
key=sys.argv[1]; cfg=json.load(open('D:/QGIS/flight_animation/scripts/facade_pts.json'))[key]
P=np.array(cfg['pts'],float); X=np.column_stack([P[:,:3],np.ones(len(P))]); uv=P[:,3:5]
M,res,rk,sv=np.linalg.lstsq(X,uv,rcond=None)      # 4x2 : u=X@M[:,0], v=X@M[:,1]
pred=X@M; err=np.linalg.norm(pred-uv,axis=1); print(key,'rank',rk,'residual px',np.round(err,0))
json.dump(dict(view=cfg['view'],M=M.tolist(),centre=cfg['centre'],radius=cfg['radius'],zmin=cfg['zmin'],zmax=cfg['zmax']),open(W+f'onz/facade_{key}.json','w'))
# overlay: slice outlines near the tower at several heights
sl=json.load(open(W+'onz/slices.json'))['slices']; ph=None
u0,v0=int(P[:,3].min())-500,int(P[:,4].min())-300; u1,v1=int(P[:,3].max())+500,int(P[:,4].max())+400
ph=cv2.imread(W+f"obl2022/{cfg['view']}.jpeg")[v0:v1,u0:u1]; sc=2; ph=cv2.resize(ph,None,fx=1/sc,fy=1/sc,interpolation=cv2.INTER_AREA)
cx,cy=cfg['centre']; 
for s in sl:
    if not (cfg['zmin']<=s['z1']<=cfg['zmax']+1): continue
    if int(round(s['z1']/1.5))%6: continue
    for p in s['polys']:
        e=np.array(p['ext']); 
        if np.hypot(e[:,0].mean()-cx,e[:,1].mean()-cy)>cfg['radius']*2: continue
        Q=np.column_stack([e,np.full(len(e),s['z1']),np.ones(len(e))])@M; Q=((Q-[u0,v0])/sc).astype(np.int32)
        cv2.polylines(ph,[Q],True,(0,255,255),1)
for (a,b,c,u,v),q in zip(P.tolist(),pred): 
    cv2.circle(ph,(int((u-u0)/sc),int((v-v0)/sc)),6,(0,255,0),2); cv2.circle(ph,(int((q[0]-u0)/sc),int((q[1]-v0)/sc)),3,(0,0,255),-1)
cv2.imwrite(W+f'obl2022/chk_{key}.jpg',ph)
