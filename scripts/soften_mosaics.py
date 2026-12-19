"""usage: soften_mosaics.py NAME -> data/work/NAME/ukosne/soft_<k>.jpg : edge-preserving smoothing + slight tone lift of N,E,S,W mosaics (Google-3D-like softness)."""
import sys, cv2, numpy as np
n=sys.argv[1]; W=f"D:/QGIS/flight_animation/data/work/{n}/ukosne/"
for k in "NESW":
    im=cv2.imread(W+f"{k}.jpg"); s=cv2.bilateralFilter(im,7,22,4); s=cv2.GaussianBlur(s,(0,0),0.8)
    f=s.astype(np.float32)/255; f=np.clip((f-0.5)*0.9+0.5+0.03,0,1)           # lower contrast, lift shadows
    g=cv2.cvtColor((f*255).astype(np.uint8),cv2.COLOR_BGR2GRAY)[...,None]/255.0; f=np.clip(g+(f-g)*0.9,0,1)  # slightly desaturate
    cv2.imwrite(W+f"soft_{k}.jpg",(f*255).astype(np.uint8),[cv2.IMWRITE_JPEG_QUALITY,93]); print(k,"ok")
