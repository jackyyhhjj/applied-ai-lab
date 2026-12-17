"""Short, session-only skeleton templates, sampled against monotonic time."""
from collections import deque
import numpy as np

def descriptor(tracks):
    features=[]
    for side in sorted(tracks):
        o=tracks[side]
        h=o.world-o.world[0]
        scale=max(.02,np.linalg.norm(h[9]))
        features.extend((h[[4,6,8,10,12,14,16,18,20]]/scale).ravel())
        features.extend(o.im[0,:2]*5)
    return np.asarray(features)

def sample(rows,start,end):
    t=np.array([r[0] for r in rows])
    times=np.linspace(start,end,16)
    i=np.clip(t.searchsorted(times),1,len(t)-1)
    a=np.where(abs(t[i]-times)<abs(t[i-1]-times),i,i-1)
    x=np.stack([rows[j][1] for j in a])
    for offset in range(27,x.shape[1],29):
        x[:,offset:offset+2]-=x[0,27:29].copy() if offset==27 else rows[a[0]][1][27:29]
    return x

class Learner:
    def __init__(self):
        self.templates={}
        self.rows=deque(maxlen=150)
        self.key=()
        self.record=None
        self.notice=''
        self.until=0
        self.tick=0
        self.result=''

    def update(self,tracks,t,request=None):
        if request:
            self.record=(request,t+2)
            self.rows.clear()
            self.until=0
            self.result=''
        key=tuple(sorted(k for k,o in tracks.items() if o.source=='model'))
        if key!=self.key or len(key)!=len(tracks) or (self.rows and t-self.rows[-1][0]>.16):
            self.rows.clear()
            self.key=key
            self.result=''
        if key and len(key)==len(tracks) and (self.templates or self.record):
            self.rows.append((t,descriptor(tracks)))
        if self.record:
            name,start=self.record
            if t<start:return '',f'准备   {start-t:.1f} 秒'
            if t<start+1.6:return '',f'做动作   {start+1.6-t:.1f} 秒'
            if len(self.rows)>=14 and self.rows[0][0]<=start+.10 and self.rows[-1][0]>=start+1.50:
                self.templates[name]=(key,sample(self.rows,start,start+1.6))
                self.notice='已学会  '+name
            else:self.notice='跟踪中断，请重试'
            self.record=None
            self.until=t+1.5
            self.rows.clear()
        if t<self.until:return '',self.notice
        if not self.templates or len(self.rows)<12:return '',''
        if t>=self.tick:
            self.tick=t+.065
            best=.155
            self.result=''
            for duration in (1.15,1.6,2.05):
                if t-self.rows[0][0]<duration-.08:continue
                x=sample(self.rows,t-duration,t)
                for name,(s,y) in self.templates.items():
                    if s!=key:continue
                    diff=(x-y)**2
                    err=np.sqrt(diff.mean()+.12*diff[:,27::29].mean()+.12*diff[:,28::29].mean())
                    if err<best:
                        best=err
                        self.result=name
        return self.result,''
