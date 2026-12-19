# usage: ortho_crop.py NAME xmin ymin xmax ymax out.jpg  (local metres; 10 cm px; grid 10 m)
import sys, cv2
n=sys.argv[1]; x0,y0,x1,y1=map(float,sys.argv[2:6]); out=sys.argv[6]
im=cv2.imread(f'D:/QGIS/flight_animation/data/work/{n}/ortho_10cm.jpg'); H,W=im.shape[:2]
px=lambda x:int(W/2+x*10); py=lambda y:int(H/2-y*10)
c=im[py(y1):py(y0),px(x0):px(x1)].copy()
for x in range(int(x0//10*10)+10,int(x1)+1,10):
    p=px(x)-px(x0); cv2.line(c,(p,0),(p,c.shape[0]),(0,255,255),1); cv2.putText(c,str(x),(p+2,12),0,0.45,(0,0,255),1)
for y in range(int(y0//10*10)+10,int(y1)+1,10):
    p=py(y)-py(y1); cv2.line(c,(0,p),(c.shape[1],p),(0,255,255),1); cv2.putText(c,str(y),(2,p-2),0,0.45,(0,0,255),1)
cv2.imwrite(out,c)
