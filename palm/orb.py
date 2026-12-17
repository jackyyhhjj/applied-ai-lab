"""Fingertip VFX. A single frame is decoded at a time."""
import cv2 as cv, numpy as np, zipfile, math
from pathlib import Path
from functools import lru_cache

TITLES=['蓝焰电浆','日轮法阵','紫星黑洞','流萤星团']
PALETTE=[(69,184,255),(255,162,52),(193,127,255),(68,252,188)]
z=zipfile.ZipFile(Path(__file__).with_name('orbs.fx'))
@lru_cache(12)
def texture(j,i):
    b=z.read(f'{j}/{i}.jpg')
    return cv.imdecode(np.frombuffer(b,np.uint8),cv.IMREAD_COLOR)[:,:,::-1].copy()

yy,xx=np.indices((360,360),dtype=np.float32)-180
shade=np.clip(1.-np.hypot(yy,xx)/171,0,1)**2
hole=np.clip((57-np.hypot(yy,xx))*.55,0,1)
def composite(img,j,t,tip,direction,radius,charge,opacity=1):
    if charge<=0 or opacity<=0:return
    u=min(1.,charge)
    f=u*u*(3-2*u)
    margin=np.minimum(tip,np.array([img.shape[1],img.shape[0]])-tip)
    limit=np.min((margin-3)/(1.29+1.18*np.abs(direction)))
    radius=min(radius,max(8,limit))
    radius=radius*(.07+.93*f)*(1+.022*math.sin(6*t))
    center=np.asarray(tip)+np.asarray(direction)*(radius*1.18+4)
    side=max(14,int(radius*360/79))
    left,top=np.round(center-side/2).astype(int)
    x,y=max(0,left),max(0,top)
    right,bottom=min(img.shape[1],left+side),min(img.shape[0],top+side)
    if right<=x or bottom<=y:return
    area=np.s_[y-top:bottom-top,x-left:right-left]
    roi=img[y:bottom,x:right]
    fx=cv.resize(texture(j,int(t*24)%72),(side,side),interpolation=cv.INTER_AREA)[area]
    mask=cv.resize((np.maximum(shade*.95,hole) if j==2 else shade*.82),(side,side))[area]
    gain=min(1,opacity)*min(1,u*6)
    base=roi.astype(np.float32)*(1-gain*mask[:,:,None])
    roi[:]=np.minimum(255,base+fx*(gain*(1-base/340))).astype('uint8')
    if u<1:
        for k in range(54):
            age=(k*.618+t*.71)%1
            b=k*7.15+age*2.4
            d=(radius+60)*(1-age)**1.7
            color=tuple(float(v*min(1,u*4)*math.sin(math.pi*age)*(1-u**3)*opacity) for v in PALETTE[j])
            px,py=np.rint(center+[d*math.cos(b),d*math.sin(b)]).astype(int)
            if 0<=py<img.shape[0] and 0<=px<img.shape[1]:
                rect=img[max(0,py-1):py+2,max(0,px-1):px+2]
                cv.add(rect,color,rect)

def pointing(h,loose):
    p=h.world
    lengths=np.linalg.norm(p-p[0],axis=1)
    a=p[6]-p[5];b=p[8]-p[6]
    align=a@b/max(.000001,np.linalg.norm(a)*np.linalg.norm(b))
    curled=sum(lengths[i]<lengths[i-2]*(1.18 if loose else 1.09) for i in (12,16,20))
    if lengths[12]>lengths[10]*1.16:return False
    return align>(.64 if loose else .82) and curled>=(2 if loose else 3) and lengths[8]>lengths[6]*1.08

class Trigger:
    def __init__(self):
        self.side=None
        self.last=-10
        self.start=0
        self.tip=None
        self.size=0
        self.status='伸出食指，收拢其余手指'
    def step(self,tracks,t,shape):
        dim=np.array([shape[1],shape[0]])
        if t-self.last>.38:self.side=None;self.tip=None
        if self.side is None:
            for side,o in tracks.items():
                if o.source=='model' and pointing(o,False):
                    self.side=side;self.start=t;break
        o=tracks.get(self.side)
        if o is not None and o.source=='model' and pointing(o,self.tip is not None):
            tip=o.im[8,:2]*dim
            v=tip-o.im[6,:2]*dim
            length=np.linalg.norm(v)
            if length>9:
                v=v/length
                radius=np.clip(np.linalg.norm((o.im[0,:2]-o.im[9,:2])*dim)*.53,26,76)
                if self.tip is None:
                    self.tip=tip;self.direction=v;self.size=radius
                elif np.linalg.norm(tip-self.tip)<max(105,self.size*3) or t-self.last>.17:
                    d=np.linalg.norm(tip-self.tip)
                    if d>1.8:self.tip+=np.clip(.14+.019*d,.18,.87)*(tip-self.tip)
                    self.direction=.78*self.direction+.22*v
                    self.direction/=max(.01,np.linalg.norm(self.direction))
                    self.size=.84*self.size+.16*radius
                else:return self.show(t)
                if self.last<self.start+.19 and t-self.last>.10:self.start=t
                self.last=t
        return self.show(t)
    def show(self,t):
        if self.tip is None or t-self.last>.38:
            self.status='伸出食指，收拢其余手指'
            return None
        u=min(1,(self.last-self.start-.20)/1.60)
        if u<=0:
            self.status='请保持手势'
            return None
        opacity=min(1,(.38-t+self.last)/.19)
        self.status='蓄力  %d%%'%int(u*100) if u<1 else '已凝聚   ·   收起食指消散'
        return self.tip,self.direction,self.size,u,opacity
