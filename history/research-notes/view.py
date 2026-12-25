from experiment import *
r=records('val')
c={}
for row in r:
 if row['speaker'] in c:continue
 v=read_crops(row['path'])
 c[row['speaker']]=np.hstack([v[i] for i in [len(v)//4,len(v)//2,len(v)*3//4]])
cv2.imwrite('rois.png',np.vstack(list(c.values())))
