"""Measure only. No changes to either test image."""
from pathlib import Path
import json, math, cv2
import numpy as np
base=Path(__file__).resolve().parent
def centers(p):
    bgr=cv2.imread(str(p))
    h,w=bgr.shape[:2]
    hue,s,v=cv2.split(cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV))
    out={}
    for k,mask in [('red',(hue<=9)|(hue>=169)),('blue',(hue>=99)&(hue<=129))]:
        fg=np.uint8(mask & (s>=154) & (v>=58))
        _,labels,stats,coords=cv2.connectedComponentsWithStats(fg)
        out[k]=sorted([(round(x/w,4),round(y/h,4)) for (_,_,_,_,size),(x,y)
                       in zip(stats[1:],coords[1:]) if size>h*w*.006])
    return out
a=centers(base.parent/'code_as_pixels/codex_edit.png')
b=centers(base/'codex/final.png')
report={'draft':a,'output':b}
assert [len(x['red']) for x in [a,b]]==[5,5] and [len(x['blue']) for x in [a,b]]==[3,3],report
offset=[math.dist(p,q) for k in a for p,q in zip(a[k],b[k])]
report.update(mean_offset=round(sum(offset)/len(offset),4),max_offset=round(max(offset),4))
(base/'codex/centers.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
