# usage: obl_crop.py VIEW x0 y0 x1 y1 scale out.jpg  -> crop of full-res photo with labelled grid (full-res coords)
import sys, cv2
v,x0,y0,x1,y1=sys.argv[1],*map(int,sys.argv[2:6]); sc=int(sys.argv[6]); out=sys.argv[7]
im=cv2.imread(f'D:/QGIS/flight_animation/data/work/obl2022/{v}.jpeg')
c=im[y0:y1,x0:x1]; c=cv2.resize(c,None,fx=1/sc,fy=1/sc,interpolation=cv2.INTER_AREA)
step=100 if sc<=2 else 200
for x in range((x0//step+1)*step,x1,step):
    p=(x-x0)//sc; cv2.line(c,(p,0),(p,c.shape[0]),(0,255,255),1); cv2.putText(c,str(x),(p+2,12),0,0.4,(0,255,255),1)
for y in range((y0//step+1)*step,y1,step):
    p=(y-y0)//sc; cv2.line(c,(0,p),(c.shape[1],p),(0,255,255),1); cv2.putText(c,str(y),(2,p-2),0,0.4,(0,255,255),1)
cv2.imwrite(out,c)
