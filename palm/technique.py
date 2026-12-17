"""Mirror-space gesture state and original procedural energy effects."""
import cv2 as cv, numpy as np, zipfile,math
from pathlib import Path
from collections import deque
from functools import lru_cache
from numpy.linalg import norm
from orb import pointing
from tracking import pinch_contact
from types import SimpleNamespace as NS
NAMES=['苍','赫','茈']
TINT=[(38,135,255),(255,41,55),(180,79,255)]
atlas=zipfile.ZipFile(Path(__file__).with_name('trinity.fx'))
@lru_cache(18)
def tile(j,i):
    return cv.imdecode(np.frombuffer(atlas.read(f'{j}/{i}'),np.uint8),1)[:,:,::-1].copy()

def saturate(a):return max(0.,min(1.,a))
def unit(a):
    return a/norm(a) if norm(a)>1e-6 else np.array([0.,-1.])
def pt(x):return tuple(np.rint(x).astype(int))
def ease(a):
    a=saturate(a)
    return a*a*(3-2*a)
def direction(x):
    return np.array([math.cos(x),math.sin(x)])
def circle(img,j,t,c,r,alpha=1):
    if r<1 or alpha<=0:return
    n=int(4.28*r)
    x,y=pt(c-n/2)
    h,w=img.shape[:2]
    a,b=max(0,x),max(0,y)
    u,v=min(w,x+n),min(h,y+n)
    if u<=a or v<=b:return
    part=img[b:v,a:u]
    tex=cv.resize(tile(j,int(t*30)%72),(n,n),interpolation=cv.INTER_LINEAR)[b-y:v-y,a-x:u-x]
    # Darken the volume behind the energy, retain camera detail at the edges.
    m=cv.cvtColor(tex,cv.COLOR_RGB2GRAY)
    opacity=cv.merge([m,m,m])
    cv.subtract(part,cv.convertScaleAbs(opacity,alpha=.54*alpha),part)
    cv.addWeighted(part,1,tex,alpha*1.16,0,part)
def rays(img,c,r,t,j):
    for i in range(21):
        u=(t*1.85+i*.618)%1
        if j==0:u=1-u
        v=direction(i*2.4+u*.48)
        d=r*(.98+u*1.22)
        color=tuple(int(u0*.86) for u0 in TINT[j])
        cv.line(img,pt(c+v*d),pt(c+v*(d+r*.09*math.sin(math.pi*u))),color,1,cv.LINE_AA)
def measure(o,dim,prior):
    im=o.im[:,:2]*dim
    tip=im[8]
    size=max(18,norm(im[0]-im[9]),norm(im[5]-im[17]))
    aim=unit(im[8]-im[6])
    red=pinch_contact(o,dim,prior==1)
    blue=pointing(o,prior==0) and norm(im[8]-im[6])>size*.18
    j=1 if red else 0 if blue else -1
    pos=(tip+im[4])/2 if red else tip
    rad=np.clip(size*(.40 if red else .47),dim[0]*.031,dim[0]*.077)
    if red:
        # A bent index points across the grip. Use the stable wrist-to-contact ray.
        aim=unit(pos-im[0])
    elif blue:pos=pos+aim*rad*.81
    return NS(j=j,pos=pos,tip=tip,wrist=im[0],aim=aim,r=rad)

class Charge:
    def __init__(self,m,t,side):
        self.side=side;self.j=m.j;self.start=self.last=t
        self.r=m.r;self.pos=m.pos.copy();self.aim=m.aim.copy()
        self.moves=deque();self.home=None;self.turned=None;self.lock=None
    def power(self,t):return ease((min(self.last,t)-self.start-.16)/1.03)
    def follow(self,m,t,w):
        if t-self.last>.14:self.moves.clear()
        self.last=t
        delta=m.pos-self.pos
        length=norm(delta)
        if length>w*.002:self.pos+=np.clip(.15+length/(w*.068),.16,.89)*delta
        self.aim=unit(self.aim*.67+m.aim*.33)
        self.r=.86*self.r+.14*m.r
        self.moves.append((t,m.pos.copy(),m.wrist.copy()))
        while self.moves and t-self.moves[0][0]>.17:self.moves.popleft()
    def flick(self,m,t,width):
        # A swipe can curl the fingertip for a frame. Require real wrist displacement.
        if not m or self.power(t)<.95 or not self.moves or t-self.last>.115:return None
        while self.moves and t-self.moves[0][0]>.18:self.moves.popleft()
        if len(self.moves)<2:return None
        old,pos,wrist=self.moves[0]
        dur=t-old
        v=m.wrist-wrist
        if .06<dur and norm(v)>width*max(.105,dur*.82) and (m.tip-pos)@v>0:
            return unit(v)

    def cast(self,t,width):
        if self.power(t)<.95 or t-self.last>.075:return
        if self.home is None:self.home=self.aim.copy()
        if len(self.moves)>=3:
            dt=t-self.moves[0][0]
            delta=self.moves[-1][1]-self.moves[0][1]
            wrist=self.moves[-1][2]-self.moves[0][2]
            if .054<dt and norm(delta)>width*max(.09,dt*.77) and norm(wrist)>.035*width:
                return unit(delta)
        if self.aim@self.home<.78:
            if self.lock is None or self.lock@self.aim<.98:
                self.lock=self.aim.copy();self.turned=t
            if t-self.turned>.36:return self.aim
        else:self.lock=None

class Scene:
    def __init__(self):
        self.slots={};self.mode='free';self.cool=0;self.shots=[]
        self.text='伸食指召唤苍   ·   捏合召唤赫';self.enter=0
        self.pos=None;self.ready=False;self.hint=None;self.hand=None
    def shoot(self,b,v,t,w):
        self.shots.append(NS(start=t,pos=b.pos.copy(),v=unit(v),j=b.j,r=b.r))
        self.mode='free';self.slots.clear();self.cool=t+.85;self.ready=False
        self.text=NAMES[b.j]+'   /   已发射'
    def update(self,tracks,t,w,h,force=False):
        dim=np.array([w,h])
        self.hint=None;self.ready=False
        self.shots=[s for s in self.shots if t-s.start<1.25]
        if t<self.cool:return
        meas={s:measure(o,dim,self.slots[s].j if s in self.slots else -1)
              for s,o in tracks.items() if o.source!='prediction'}
        if self.mode=='fuse':
            if t-self.enter<.72:
                self.text='苍  ×  赫    /    融合中'
                return
            self.mode='purple';self.enter=t
            self.purple=Charge(NS(j=2,r=self.radius,pos=self.center,aim=self.dir),t,self.hand)
            self.purple.start=t-2
            self.purple.home=self.dir.copy()
            self.slots.clear()
        if self.mode=='purple':
            b=self.purple
            m=meas.get(self.hand)
            if not m or m.j!=0:
                options=[(s,o) for s,o in meas.items() if o.j==0]
                if options:self.hand,m=options[0]
            if m and m.j==0:
                m.r=self.radius
                b.follow(m,t,w)
            elif m and t-self.enter>.28:
                v=b.flick(m,t,w)
                if v is not None:self.shoot(b,v,t,w);return
            if t-b.last>1.2:
                self.mode='free';self.text='手势结束';return
            self.text='虚式「茈」   /   甩动或转向定住发射'
            self.ready=True;self.hint=b
            if t-self.enter>.24:
                v=b.aim if force else b.cast(t,w)
                if v is not None:self.shoot(b,v,t,w)
            return
        for s in list(self.slots):
            if t-self.slots[s].last>.34:del self.slots[s]
        if len(self.slots)==1 and len(meas)==1:
            b=next(iter(self.slots.values()))
            v=b.flick(meas.get(b.side),t,w)
            if v is not None:self.shoot(b,v,t,w);return
        for s,m in meas.items():
            if m.j<0:continue
            b=self.slots.get(s)
            if b is None or (b.j!=m.j and t-b.last>.13):
                b=self.slots[s]=Charge(m,t,s)
            if b.j==m.j:b.follow(m,t,w)
        both=sorted(self.slots.values(),key=lambda b:b.j)
        if len(both)==2 and both[0].j!=both[1].j:
            blue,red=both
            self.text='让两个光球慢慢靠近'
            for b in both:b.moves.clear();b.home=None;b.lock=None
            if min(b.power(t) for b in both)>.65:
                d=norm(blue.pos-red.pos)
                if d<(blue.r+red.r)*1.45 and t-min(b.last for b in both)<.18:
                    self.mode='fuse';self.enter=t;self.hand=blue.side
                    self.dir=blue.aim.copy();self.center=(blue.pos+red.pos)*.5
                    self.radius=max(blue.r,red.r)*1.38
                    self.axis=unit(blue.pos-self.center);self.offset=d*.5
            return
        self.text='伸食指召唤苍   ·   捏合召唤赫'
        for b in both:
            k=b.power(t)
            if k<.95:
                self.text=NAMES[b.j]+f'    /    凝聚 {k:.0%}';continue
            self.text=NAMES[b.j]+'    /    甩动或转向定住发射'
            self.ready=True;self.hint=b
            v=b.aim if force else b.cast(t,w)
            if v is not None:self.shoot(b,v,t,w);break
    def draw(self,img,t):
        h,w=img.shape[:2]
        if self.mode=='free':
            for b in self.slots.values():
                k=b.power(t)
                if k<=0:continue
                opacity=saturate((.34-t+b.last)/.16)
                r=b.r*(.18+.82*k)
                circle(img,b.j,t,b.pos,r,opacity*min(1,8*k))
                if opacity>.7:rays(img,b.pos,r,t,b.j)
        elif self.mode=='fuse':
            u=ease((t-self.enter)/.72)
            x,y=self.axis
            v=direction(math.atan2(y,x)+u*3.45)
            for j in (0,1):
                c=self.center+v*(1-2*j)*self.offset*(1-u)
                circle(img,j,t,c,self.radius*(.8-.4*u),1-u*u)
            circle(img,2,t,self.center,self.radius*ease(u*1.25),u)
            cv.ellipse(img,pt(self.center),(int(self.radius*2.1*u),int(self.radius*.66*u)),25,0,360,(202,147,255),2,cv.LINE_AA)
        else:
            b=self.purple
            circle(img,2,t,b.pos,b.r,saturate((1.2-t+b.last)/.32))
            rays(img,b.pos,b.r,t,2)
        if self.hint and self.ready and not self.shots:
            b=self.hint
            cv.arrowedLine(img,pt(b.pos+b.aim*b.r*1.14),pt(b.pos+b.aim*b.r*1.63),(235,239,255),2,cv.LINE_AA,tipLength=.37)
        for s in self.shots:
            age=t-s.start
            speed=w*1.48
            head=s.pos+s.v*age*speed
            tail=s.pos+s.v*max(0,age-.20)*speed
            if age<.37:
                cv.circle(img,pt(s.pos),int(s.r*(1+4*age)),TINT[s.j],max(1,int(5-13*age)),cv.LINE_AA)
            if np.any(head < -w*.42) or np.any(head > [w*1.42,h+w*.42]):continue
            for k in range(4):
                u=k/4
                circle(img,s.j,t-.055*(4-k),tail+(head-tail)*u,s.r*(.35+.55*u),.15+.35*u)
            for k in range(7):
                v=np.array([-s.v[1],s.v[0]])*math.sin(k*4+t*33)*s.r*.32
                cv.line(img,pt(tail+v),pt(head),TINT[s.j] if k<6 else (245,230,255),max(1,int(s.r*(.16 if k<6 else .10))),cv.LINE_AA)
            circle(img,s.j,t,head,s.r*1.08)
        return img
