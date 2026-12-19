# Camera pose fitting for oblique photos. usage: obl_pose.py VIEW   (GCPs from obl_gcps.json)
import sys, json, numpy as np, cv2
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares
W='D:/QGIS/flight_animation/data/work/'
dtm=np.load(W+'onz/dtm_1m.npy')
def gz(x,y): return map_coordinates(dtm,[[ (y+350)],[ (x+350)]],order=1)[0] if np.isscalar(x) else map_coordinates(dtm,[y+350,x+350],order=1)
IMW,IMH=14043,9933
def lookat(C,T,up=(0,0,1)):
    f=T-C; f/=np.linalg.norm(f); r=np.cross(f,up); r/=np.linalg.norm(r); d=np.cross(f,r)
    return np.stack([r,d,f])
def K(f,cx=IMW/2,cy=IMH/2): return np.array([[f,0,cx],[0,f,cy],[0,0,1.]])
def pts3d(g):
    out=[]
    for p in g:
        x,y=p['xy']; z=p['z'] if 'z' in p else float(gz(x,y))+p.get('dz',0)
        out.append([x,y,z])
    return np.array(out,float)
def project(P,rvec,tvec,f,dist=None):
    q,_=cv2.projectPoints(P.reshape(-1,1,3),rvec,tvec,K(f),dist); return q.reshape(-1,2)
PRIOR_SIG=[900,900,500]
def solve(g,C0,T0,f0=17400,free_f=True):
    P=pts3d(g); uv=np.array([p['uv'] for p in g],float)
    R=lookat(np.array(C0,float),np.array(T0,float)); rv0=cv2.Rodrigues(R)[0].ravel(); t0=-R@np.array(C0,float)
    def res(x):
        f=x[6] if free_f else f0
        R=cv2.Rodrigues(x[:3])[0]; C=-R.T@x[3:6]
        prior=(C-np.array(C0,float))/np.array(PRIOR_SIG)*30   # soft prior on camera position (px-equivalent)
        return np.r_[(project(P,x[:3],x[3:6],f)-uv).ravel(),prior]
    x0=np.r_[rv0,t0,f0]
    r=least_squares(res,x0,x_scale=np.r_[[0.01]*3,[10]*3,1000],loss='soft_l1',f_scale=15)
    x=r.x; f=x[6] if free_f else f0
    err=np.linalg.norm(project(P,x[:3],x[3:6],f)-uv,axis=1)
    R=cv2.Rodrigues(x[:3])[0]; C=-R.T@x[3:6]
    return dict(rvec=x[:3].tolist(),tvec=x[3:6].tolist(),f=float(f),C=C.tolist(),err=err.tolist())
if __name__=='__main__':
    v=sys.argv[1]; cfg=json.load(open('D:/QGIS/flight_animation/scripts/obl_gcps.json'))[v]
    s=solve(cfg['gcps'],cfg['C0'],cfg['T0'],cfg.get('f0',17400),cfg.get('free_f',False))
    print(v,'cam',np.round(s['C'],1),'f',round(s['f']),'err px',np.round(s['err'],0))
    json.dump(s,open(W+f'obl2022/pose_{v}.json','w'))
    # predictions for checks
    for name,(x,y,dz) in cfg.get('check',{}).items():
        P=np.array([[x,y,float(gz(x,y))+dz]]); u=project(P,np.array(s['rvec']),np.array(s['tvec']),s['f'])[0]
        print('  pred',name,np.round(u).astype(int))
