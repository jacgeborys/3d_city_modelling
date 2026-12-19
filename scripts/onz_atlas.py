"""Rectify walls from full-resolution Warsaw / MGGP AERO exports. QGIS Python."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from onz_register import D,WORK,photo,Image,np,json
# Rectangles in rotated export coordinates registered to the 7x7 z21 tile grids.
PATCH=np.array([[8989.7,2781.62,1023.41,1029.95],[5447.03,5603.99,1027.42,1022.24],[8178.72,3017,1021.33,1030.09],[7829.21,5187.03,1030,1023.05]])
def higher(quad,i):
    l,t,w,h=PATCH[i]
    return np.all(quad.max(axis=0)>[l,t]) and np.all(quad.min(axis=0)<[l+w,t+h])


def rates(xy,fit):
    r=np.array(fit['roof'])
    q=r[:,3:5]
    rates=[]; scatter=[]
    for part in np.array_split(xy,20):
        d2=np.sum((part[:,None]-r[None,:,:2])**2,axis=2)
        w=(r[:,5]**3)/(d2+46**2)**1.55
        w/=w.sum(axis=1,keepdims=True)
        a=w@q
        for _ in range(3):
            e=np.linalg.norm(q[None]-a[:,None],axis=2)
            wt=w/np.maximum(e,.28)
            a=wt@q/wt.sum(axis=1,keepdims=True)
        rates.extend(a); scatter.extend((w*e).sum(axis=1))
    return np.array(rates),np.array(scatter)

def plan(v,hmap,fit,i):
    a,b,c,t=v.transpose(1,0,2)
    mid=v.mean(axis=1)
    side=b[:,:2]-a[:,:2]
    n=side[:,::-1]*[-1.,1.]/np.linalg.norm(side,axis=1)[:,None]
    m=np.array(fit['matrix'])
    k,uncertainty=rates(mid[:,:2],fit)
    ray=-k@np.linalg.inv(m[1:])
    face=np.sum(n*ray,axis=1)/np.linalg.norm(ray,axis=1)
    uv=m[0]+v[:,:,:2]@m[1:]+v[:,:,2:]*k[:,None]
    frame=[14043,9933][::(-1 if i%2 else 1)]
    good=face>.17
    # Trace a grid of sight lines through the metre-resolution LiDAR heights.
    # A setback prevents the wall's own survey pixels from occluding it.
    ix=np.flatnonzero(good)
    u,z=np.meshgrid(np.linspace(.07,.93,6),np.linspace(.06,.94,9))
    samples=a[ix,None]+(b-a)[ix,None]*u.reshape(1,-1,1)+(t-a)[ix,None]*z.reshape(1,-1,1)
    high=np.zeros(samples.shape[:2],bool)
    for dz in range(3,192,3):
        at=samples[:,:,:2]+ray[ix,None]*dz
        x,y=np.floor(at*[1,-1]+350).astype(int).transpose(2,0,1)
        high|=(hmap[y.clip(0,699),x.clip(0,699)]>samples[:,:,2]+dz+1)&(x>=0)&(x<700)&(y>=0)&(y<700)
    vis=np.zeros((len(v),9,6),bool)
    vis[ix]=~high.reshape(-1,9,6)
    loc=m[0]+samples[:,:,:2]@m[1:]+samples[:,:,2:]*k[ix,None]
    inside=((loc>1)&(loc<np.array(frame)-1)).all(axis=2)
    vis[ix]&=inside.reshape(-1,9,6)
    good[ix]&=inside.any(axis=1)
    fraction=vis.mean(axis=(1,2))
    risk=(uncertainty*mid[:,2].clip(0)/12.5)
    score=np.where(good,face.clip(0)**.85*(.07+.93*fraction)/(1+.055*risk),-1)
    return score,uv,vis,face,risk

def pack(sizes,width=8192):
    boxes={};x=y=h=0
    for j in sizes[:,1].argsort()[::-1]:
        w,t=map(int,sizes[j]+8)
        if x+w>width:x=0;y+=h;h=0
        boxes[int(j)]=(x+4,y+4,w-8,t-8)
        x+=w;h=max(h,t)
    return boxes,(width,int(y+h))

def main(tag):
    target=D/(tag+'.json')
    if target.exists():raise FileExistsError(target)
    raw=json.loads((D/'ONZ_district_input.json').read_text())
    ids=np.array([i for i,v in raw]);v=np.array([v for i,v in raw])
    length=np.linalg.norm(v[:,1,:2]-v[:,0,:2],axis=1)
    height=v[:,2,2]-v[:,0,2]
    area=length*height
    hmap=np.load(WORK/'onz/hmap_1m.npy')+np.load(WORK/'onz/dtm_1m.npy')[:700,:700]
    projections=[plan(v,hmap,f,i) for i,f in enumerate(json.load(open(D/'ONZ_registration.json')))]
    scores=np.array([p[0] for p in projections])
    choice=scores.argmax(axis=0)
    valid=scores.max(axis=0)>0
    hi=np.array([higher(projections[i][1][j],i) and valid[j] and projections[i][2][j].any() for j,i in enumerate(choice)])
    print('z21 intersections',hi.sum())
    sizes=np.maximum(np.rint(np.c_[length,height]*np.where(hi,21.85,12.5)[:,None]).astype(int),6)
    # Reserve one neutral texel for surfaces outside all four photographs.
    sizes[~valid]=6
    boxes,size=pack(sizes,10240)
    print('atlas',size,'walls',len(v),'uncovered',sum(~valid),'area',round(area[~valid].sum()),flush=True)
    atlas=Image.new('RGB',size,(137,144,148))
    records={}
    for i,k in enumerate('NESW'):
        im=photo(i)
        patch=Image.open(WORK/f'onz/ukosne/u2022_pop_{k}_wymaskowane.png').convert("RGB")
        alpha=Image.new("L",patch.size,255)
        if i==0:
            pair=Image.new('RGB',(480,240))
            pair.paste(im.crop((9258,2897,9532,3172)).resize((240,240)))
            pair.paste(patch.crop((470,200,950,680)).resize((240,240)),(240,0))
            with (D/(tag+'_export_vs_z21.jpg')).open('xb') as f:pair.save(f,'JPEG',quality=96)
        score,uv,vis,cos,risk=projections[i]
        chosen=np.flatnonzero(choice==i)
        print(k,len(chosen),round(area[chosen].sum()),flush=True)
        for j in chosen:
            x,y,w,h=boxes[j]
            mask=vis[j,::-1]
            frac=float(mask.mean())
            records[str(ids[j])]=[x,y,w,h,k if valid[j] else '-',round(frac,3),round(float(cos[j]),2),round(float(risk[j]),2)]
            if not valid[j] or not mask.any():continue
            # Pixel axes run from top left down to bottom left then across.
            quad=uv[j,[3,0,1,2]].ravel()
            crop=im.transform((w,h),Image.Transform.QUAD,quad,Image.Resampling.BICUBIC)
            if hi[j]:
                local=((quad.reshape(4,2)-PATCH[i,:2])*1792/PATCH[i,2:]).ravel()
                crop.paste(patch.transform((w,h),Image.Transform.QUAD,local,Image.Resampling.BICUBIC),
                           (0,0),alpha.transform((w,h),Image.Transform.QUAD,local))
            if frac<1 or (quad<1).any() or (quad.reshape(4,2)>=np.array(im.size)-1).any():
                # Repeat an exposed strip into each hidden base. Keep this
                # explicitly classified as inferred in the review list.
                a=np.array(crop)
                for col in range(6):
                    l=round(w*col/6);r=round(w*(col+1)/6)
                    visrows=np.flatnonzero(mask[:,col])
                    if not len(visrows):
                        donor=int(np.argmin(np.where(mask.any(axis=0),abs(np.arange(6)-col),100)))
                        dl=round(w*donor/6)
                        a[:,l:r]=a[:,min(dl,w-r+l):min(dl,w-r+l)+r-l]
                        visrows=np.flatnonzero(mask[:,donor])
                    start=round(h*visrows[0]/9)
                    end=max(start+1,round(h*(visrows[-1]+1)/9))
                    a[:,l:r]=a[start+(np.arange(h)-start)%(end-start),l:r]
                black=(a.max(axis=2)<1)
                if black.any():
                    from scipy.ndimage import distance_transform_edt
                    nearest=distance_transform_edt(black,return_distances=False,return_indices=True)
                    a[black]=a[tuple(nearest[:,black])]
                crop=Image.fromarray(a)
            atlas.paste(crop,(x,y))
            for cx,dx in ((0,-4),(w-1,w)):
                atlas.paste(crop.crop((cx,0,cx+1,h)).resize((4,h)),(x+dx,y))
            for cy,dy in ((0,-4),(h-1,h)):
                atlas.paste(atlas.crop((x-4,y+cy,x+w+4,y+cy+1)).resize((w+8,4)),(x-4,y+dy))
        del im
    with (D/(tag+'.jpg')).open('xb') as f:atlas.save(f,'JPEG',quality=95,subsampling=0)
    with target.open('x') as f:json.dump(dict(size=size,z21=ids[hi].tolist(),records=records),f)

if __name__=='__main__':main(sys.argv[1])
