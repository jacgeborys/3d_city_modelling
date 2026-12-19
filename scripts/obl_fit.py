# Photo-to-LiDAR pose fit. usage: obl_fit.py VIEW stage   (stage: de | refine)
import sys, json, time, numpy as np, cv2, rasterio
from scipy.optimize import differential_evolution, minimize
W='D:/QGIS/flight_animation/data/work/'
IMW,IMH=14043,9933
Z0=113.96136474609375; X0,Y0=636409,487105
def load_points(step):  # step in 0.25 m px: 4 -> 1 m, 2 -> 0.5 m
    r=rasterio.open(W+'onz/dsm_025.tif'); d=r.read(1); b=r.bounds
    d=d[::step,::step].astype(np.float32); nr,nc=d.shape
    xs=b.left+(np.arange(nc)*step+0.5)*0.25-X0; ys=b.top-(np.arange(nr)*step+0.5)*0.25-Y0
    X,Y=np.meshgrid(xs,ys); ok=d>-1000
    ort=cv2.imread(W+'onz/ortho_10cm.jpg',0); Ho=ort.shape[0]
    g=cv2.resize(ort,(nc,nr),interpolation=cv2.INTER_AREA).astype(np.float32)  # box roughly same extents
    # sample ortho at exact positions
    u=(X+350)*10; v=(350-Y)*10
    g=cv2.remap(ort,u.astype(np.float32),v.astype(np.float32),cv2.INTER_AREA if False else cv2.INTER_LINEAR).astype(np.float32)
    return np.column_stack([X[ok],Y[ok],d[ok]-Z0]).astype(np.float32), g[ok]
def cam_from(p):
    Tx,Ty,d,az,el,f,roll=p; az=np.radians(az); el=np.radians(el)
    T=np.array([Tx,Ty,0.]); C=T+d*np.array([-np.cos(el)*np.cos(az),-np.cos(el)*np.sin(az),np.sin(el)])
    fw=T-C; fw/=np.linalg.norm(fw); r=np.cross(fw,[0,0,1.]); r/=np.linalg.norm(r); dn=np.cross(fw,r)
    cr,sr=np.cos(np.radians(roll)),np.sin(np.radians(roll))
    r2=cr*r+sr*dn; d2=-sr*r+cr*dn
    R=np.stack([r2,d2,fw]); return R,-R@C,C,f
def render(pts,col,p,sc,w,h):
    R,t,C,f=cam_from(p); Pc=pts@R.T+t; z=Pc[:,2]; m=z>10
    u=(f*Pc[m,0]/z[m]+IMW/2)/sc; v=(f*Pc[m,1]/z[m]+IMH/2)/sc
    ui=np.round(u).astype(np.int32); vi=np.round(v).astype(np.int32); k=(ui>=0)&(ui<w)&(vi>=0)&(vi<h)
    ui,vi,zz,cc=ui[k],vi[k],z[m][k],col[m][k]
    o=np.argsort(-zz); img=np.zeros((h,w),np.float32); msk=np.zeros((h,w),np.uint8)
    img[vi[o],ui[o]]=cc[o]; msk[vi[o],ui[o]]=1
    msk=cv2.morphologyEx(msk,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    img=cv2.medianBlur(img.astype(np.uint8),3).astype(np.float32)
    return img,msk
def bandpass(g,s1=1.0,s2=5.0):
    g=g.astype(np.float32); return cv2.GaussianBlur(g,(0,0),s1)-cv2.GaussianBlur(g,(0,0),s2)
def photo_gray(v,sc):
    fn=W+f'obl2022/gray_{v}_{sc}.npy'
    try: return np.load(fn)
    except Exception:
        im=cv2.imread(W+f'obl2022/{v}.jpeg',0); g=cv2.resize(im,(IMW//sc,IMH//sc),interpolation=cv2.INTER_AREA); np.save(fn,g); return g
def score(pts,col,p,sc,pg_bp,w,h,anchors=None):
    img,msk=render(pts,col,p,sc,w,h)
    if msk.sum()<0.05*w*h: return 1.0
    rb=bandpass(img,1.0,5.0)
    m=msk.astype(bool); a=rb[m]; b=pg_bp[m]
    a=a-a.mean(); b=b-b.mean(); c=(a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum()+1e-9)
    pen=0
    if anchors:
        R,t,C,f=cam_from(p)
        for P,uv in anchors:
            q=R@P+t
            if q[2]<=0: pen+=5; continue
            e=np.hypot(f*q[0]/q[2]+IMW/2-uv[0],f*q[1]/q[2]+IMH/2-uv[1]); pen+=min(e/2000,1.0)*0.15
    return -c+pen
if __name__=='__main__':
    v=sys.argv[1]; stage=sys.argv[2]; t0=time.time()
    cfg=json.load(open('D:/QGIS/flight_animation/scripts/obl_fit_cfg.json'))[v]
    anchors=[(np.array(a['P'],float),a['uv']) for a in cfg.get('anchors',[])]
    if stage=='de':
        sc=16; pts,col=load_points(4); w,h=IMW//sc,IMH//sc
        pg=bandpass(photo_gray(v,sc),1.0,5.0)
        b=cfg['bounds']
        fn=lambda p:score(pts,col,p,sc,pg,w,h,anchors)
        res=differential_evolution(fn,b,popsize=12,maxiter=int(cfg.get('maxiter',40)),seed=1,tol=1e-4,workers=1,updating='immediate',polish=False,
            callback=lambda xk,convergence=None:print(' best',np.round(xk,1),round(fn(xk),4),f'{time.time()-t0:.0f}s',flush=True) )
        json.dump(dict(p=res.x.tolist(),score=res.fun),open(W+f'obl2022/fit_{v}_de.json','w')); print('DE done',res.x,res.fun)
    else:
        p0=np.array(json.load(open(W+f'obl2022/fit_{v}_{stage}.json'))['p']) if stage!='refine' else np.array(json.load(open(W+f'obl2022/fit_{v}_de.json'))['p'])
        for sc,step in [(8,2),(4,2)]:
            pts,col=load_points(step); w,h=IMW//sc,IMH//sc; pg=bandpass(photo_gray(v,sc),1.0,5.0 if sc>4 else 8.0)
            fn=lambda p:score(pts,col,p,sc,pg,w,h,None)
            r=minimize(fn,p0,method='Powell',options=dict(xtol=1e-2,ftol=1e-5,maxiter=6,
                direc=np.diag([5,5,10,0.5,0.5,150,0.3])))
            p0=r.x; print('sc',sc,'score',round(r.fun,4),np.round(p0,2),f'{time.time()-t0:.0f}s',flush=True)
        json.dump(dict(p=p0.tolist(),score=r.fun),open(W+f'obl2022/fit_{v}_refine.json','w'))
