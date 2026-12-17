"""Causal skeleton tracking. Times are monotonic seconds."""
from types import SimpleNamespace
import numpy as np
from pose import Pose
from skeleton import EDGES
from numpy.linalg import norm
SIDES=('Left','Right')
PALM=[0,5,9,13,17]
PARENT=np.array([0,0,1,2,3,0,5,6,7,0,9,10,11,0,13,14,15,0,17,18,19])
BONES=np.arange(1,21).reshape(5,4)
HOLD=.20

def array(points):
    return np.array([(p.x,p.y,p.z) for p in points])

def constrain(h,ref):
    delta=h-h[PARENT]
    lengths=norm(delta,axis=1)
    if ref is None: return h,lengths
    ratio=lengths/np.maximum(ref,.0001)
    bad=(ratio<.68)|(ratio>1.34)
    target=np.clip(lengths,.90*ref,1.10*ref)
    delta*= (target/np.maximum(lengths,.0001))[:,None]
    result=h.copy()
    result[1:]=(h[0]+np.cumsum(delta[BONES],axis=1)).reshape(20,3)
    return result,np.where(bad,ref,.97*ref+.03*lengths)

def smooth(old,raw,dt,scale):
    # Increase cutoff for fast motion, with a small dead band for static jitter.
    speed=norm(raw-old,axis=1)/dt
    cutoff=2.2+np.minimum(42,scale*np.maximum(0,speed-3.6/scale))
    alpha=1-np.exp(-2*np.pi*cutoff*dt)
    return old+alpha[:,None]*(raw-old)

def predict(o,t):
    dt=t-o.t
    v=o.vel
    palm=np.median(v[PALM],axis=0)
    return o.im+palm*.17*(1-np.exp(-dt/.17))+(v-palm)*.042*(1-np.exp(-dt/.042))

def state(old,t,im,world,score,overlap):
    dt=t-old.t if old else 1.
    if old and (dt>.22 or norm(old.im[0,:2]-im[0,:2])>.42): old=None
    flags=np.zeros(21,dtype=bool)
    vel=np.zeros_like(im)
    if old:
        dt=max(dt,.008)
        error=im-predict(old,t)
        residual=error-np.median(error[PALM],axis=0)
        size=max(.05,norm(im[0,:2]-im[9,:2]))
        flags=norm(residual[:,:2],axis=1)>size*(.52 if overlap else .9)
        if overlap and dt<.085:
            im[flags]-=.6*residual[flags]
        im=smooth(old.im,im,dt,26)
        vel=.45*old.vel+.55*np.clip((im-old.im)/dt,-2.2,2.2)
        world=smooth(old.world,world,dt,72)
    world,ref=constrain(world,old.ref if old else None)
    return SimpleNamespace(im=im,world=world,t=t,ref=ref,vel=vel,score=score,
        flags=flags,age=0,source='model',count=old.count+1 if old else 1,gesture='',prob=0,
        pinch=norm(world[4]-world[8])/max(.001,norm(world[5]-world[17])))

def pinch_contact(o,dim,held=False):
    # Monocular depth is unreliable for an edge-on OK pose. Check contact
    # in aspect-correct pixels, using the longer palm axis as scale.
    p=o.im[:,:2]*dim
    length=max(norm(p[0]-p[9]),norm(p[5]-p[17]),1.)
    gap=norm(p[4]-p[8])/length
    reach=norm(p[8]-p[0])/length
    if gap>(.39 if held else .30) or reach<.64:return False
    if o.gesture=='Closed_Fist':return False
    if o.pinch<(.46 if held else .34):return True
    if gap>(.285 if held else .205):return False
    # The two fingertips meet away from the index base, with the
    # middle knuckle set back from the contact patch.
    contact=(p[4]+p[8])*.5
    ring=norm(p[6]-contact)/length
    away=norm(p[5]-contact)/length
    h=o.world
    open_count=sum(norm(h[i]-h[0])>1.06*norm(h[i-2]-h[0]) for i in (12,16,20))
    return (reach>.85 and away>.29 and ring>.16 and
            (open_count>=1 or (reach>1.12 and away>.49)) and
            gap<ring*(.91 if held else .75))

class Tracker:
    def __init__(self,filter_type,names):
        self.hist={}
        self.filter_type=filter_type
        self.filters={}
        self.pose=Pose()
        self.names=names
        self.last_distance=None
        self.action=''
        self.pinch={}

    def update(self,r,t,threshold,hold=True,dim=(640,480)):
        self.hist={s:o for s,o in self.hist.items() if t-o.t<.32}
        images=[array(h) for h in r.hand_landmarks]
        worlds=[array(h) for h in r.hand_world_landmarks]
        centers=[im[PALM,:2].mean(0) for im in images]
        overlap=len(images)==2 and norm(centers[0]-centers[1])<.27
        forecasts={s:predict(o,t) for s,o in self.hist.items()}
        def cost(i,side):
            c=r.handedness[i][0]
            penalty=max(0,2*c.score-1)*.24 if c.category_name!=side else 0
            if side not in forecasts: return penalty+.15
            old=forecasts[side]
            d=norm(old[:,:2]-images[i][:,:2],axis=1)
            return penalty+min(.55,1.6*np.mean(d[PALM])+.55*np.median(d))
        order=min((SIDES,SIDES[::-1]),key=lambda order:sum(cost(i,order[i]) for i in range(len(images))))
        out={}
        for i,im in enumerate(images):
            side=order[i]
            c=r.handedness[i][0]
            o=state(self.hist.get(side),t,im,worlds[i],c.score if c.category_name==side else 1-c.score,overlap)
            if o.count==1 or t-self.hist[side].t>.10:
                self.filters[side]=self.filter_type()
                self.pinch[side]=False
            self.hist[side]=o
            c=r.gestures[i][0] if i<len(r.gestures) and r.gestures[i] else None
            raw,score=(c.category_name,c.score) if c else ('',0)
            if threshold<.68 and (raw not in self.names or score<threshold):
                fallback=self.pose.predict(worlds[i])
                if fallback: raw,score=fallback,-1
            o.gesture,o.prob=self.filters[side].update(raw,score,threshold)
            self.pinch[side]=pinch_contact(o,dim,self.pinch.get(side,False))
            o.pinching=self.pinch[side]
            out[side]=o
        self.action=''
        if len(out)==2:
            a,b=out['Left'],out['Right']
            dist=norm((a.im[8]-b.im[8])[:2]*[1,.75])
            if a.pinching and b.pinching:
                if self.last_distance is None:self.last_distance=dist
                self.action='expand' if dist>self.last_distance+.045 else 'shrink' if dist<self.last_distance-.045 else 'dual_pinch'
            else:
                self.last_distance=None
                if overlap:self.action='near'
        else:self.last_distance=None
        if hold:
            for side,o in self.hist.items():
                if side in out or t-o.t>HOLD or o.count<2:continue
                p=SimpleNamespace(**vars(o))
                p.im=forecasts[side]
                p.age=round(1000*(t-o.t))
                p.source='prediction'
                p.gesture,p.prob,p.pinching='',0,False
                out[side]=p
        return out
