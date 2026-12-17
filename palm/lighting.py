"""Real-time local lighting compositor. Context must be used from its creating thread."""
import sys,time,math
from pathlib import Path
import numpy as np
import cv2 as cv
from technique import ease,saturate,direction,pt
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'graphics'))
import moderngl as gl
VERT="""#version 330
void main(){
 vec2 corner=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
 gl_Position=vec4(corner*2.-1.,0.,1.);
}"""
def mask_for(tracks,w,h):
    # Weight the palm and each finger separately. The distal index is allowed to cover the rear halo.
    mask=np.zeros((h,w,2),np.uint8)
    for hand in tracks.values():
        p=hand.im[:,:2]*[w,h]
        size=max(np.linalg.norm(p[0]-p[9]),np.linalg.norm(p[5]-p[17]))
        if size<5 or size>w*.5:continue
        if np.count_nonzero(p[:,0])<15:continue
        pts=np.int32(np.rint(p))
        cv.fillConvexPoly(mask,cv.convexHull(pts[[0,1,2,5,9,13,17]]),(230,0))
        for i in [1,5,9,13,17]:
            for k in range(3):
                thick=max(2,int(size*(.22-.026*k)))
                cv.line(mask,tuple(pts[i+k]),tuple(pts[i+k+1]),(255,220 if k==2 else 0),thick)
    return cv.GaussianBlur(mask,(7,7),1.35)

def elements(sc,t,w,h,anime=False):
    items=[]
    wave=(0.,0.,0.,0.)
    def add(j,pos,r,power,v=(0.,0.),length=0.):
        if r>1 and power>.001:items.append(((pos[0],pos[1],r,power),(j,v[0],v[1],length)))
    if sc.mode=='free':
        for o in sc.slots.values():
            k=o.power(t)
            add(o.j,o.pos,o.r*(.14+.86*k)*(1+.165*math.sin(k*math.pi*1.25)*math.sin(k*math.pi) if anime else 1),saturate((.34-t+o.last)/.16)*min(1,6*k))
    elif sc.mode=='fuse':
        u=ease((t-sc.enter)/.72)
        if anime:
            phase=saturate((t-sc.enter)/.72)
            # The orbit breaks into a suspended compression and a fast release.
            u=.53*ease(phase/.47)+.47*ease((phase-.62)/.33)
        v=direction(math.atan2(sc.axis[1],sc.axis[0])+u*3.55)
        for j in (0,1):
            add(j,sc.center+v*(1-2*j)*sc.offset*(1-u),sc.radius*(.76-.52*u),1-ease((u-.26)/.52))
        if anime:
            v=ease((phase-.58)/.33)
            add(2,sc.center,sc.radius*(.24+.76*v+.28*math.sin(v*math.pi)),ease((phase-.32)/.2))
        else:add(2,sc.center,sc.radius*ease((u-.22)/.7),ease((u-.20)/.54))
        wave=(*sc.center,sc.radius*2.65*u,math.sin(u*math.pi))
    else:
        o=sc.purple
        add(2,o.pos,o.r,saturate((1.2-t+o.last)/.32))
    for o in sc.shots:
        age=t-o.start
        if age<.34:wave=(*o.pos,o.r*(.7+age*8),1-age/.34)
        head=o.pos+o.v*w*1.48*age
        if -.4*w<head[0]<1.4*w and -.4*w<head[1]<h+.4*w:
            add(o.j,head,o.r*1.07,1,o.v,min(.21,age)*w*1.48)
    return items[:3],wave

class Lighting:
    def __init__(self):
        ctx=self.ctx=gl.create_standalone_context(require=330)
        self.device=ctx.info['GL_RENDERER']
        self.program=ctx.program(vertex_shader=VERT,fragment_shader=(ROOT/'light.frag').read_text('utf8'))
        self.quad=ctx.vertex_array(self.program,[])
        for i,name in enumerate(['scene','hands','volume']):self.program[name].value=i
        self.vol=ctx.texture3d((48,48,48),1,np.random.default_rng(351).integers(0,256,48**3,dtype=np.uint8).tobytes())
        self.vol.filter=(gl.LINEAR,gl.LINEAR)
        self.size=None
        self.zero=None
    def setup(self,w,h):
        if self.size:
            for o in [self.dst,self.color,self.cam,self.mask]:o.release()
        self.size=(w,h)
        self.cam=self.ctx.texture((w,h),3)
        self.cam.repeat_x=self.cam.repeat_y=False
        self.mask=self.ctx.texture((w//3,h//3),2)
        self.mask.repeat_x=self.mask.repeat_y=False
        self.color=self.ctx.texture((w,h),4)
        self.dst=self.ctx.framebuffer([self.color])
        self.program['size'].value=(w,h)
    def draw(self,img,sc,t,tracks,bounce=1.,guide=False,anime=False):
        h,w=img.shape[:2]
        items,wave=elements(sc,t,w,h,anime)
        if not items and not wave[2]:return img
        if self.size!=(w,h):self.setup(w,h)
        if self.zero is None:self.zero=t
        p=self.program
        p['seconds'].value=t-self.zero
        p['count'].value=len(items)
        p['bounce'].value=bounce
        p['anime'].value=anime
        impact=0.
        if sc.mode=='fuse':
            impact=math.exp(-((t-sc.enter-.485)/.085)**2)
        if sc.shots:impact=max(impact,math.exp(-((t-sc.shots[-1].start-.05)/.066)**2))
        p['impact'].value=impact if anime else 0.
        p['wave'].value=wave
        slots=np.zeros((3,2,4),'f')
        if items:slots[:len(items)]=items
        for i,key in enumerate(['balls','motion']):p[key].write(slots[:,i].tobytes())
        self.cam.write(np.ascontiguousarray(img))
        self.mask.write(mask_for(tracks,w//3,h//3))
        self.cam.use(0);self.mask.use(1);self.vol.use(2)
        self.dst.use()
        self.quad.render(vertices=3)
        self.dst.read_into(img,components=3,alignment=1)
        if guide and sc.hint and sc.ready:
            b=sc.hint
            cv.arrowedLine(img,pt(b.pos+b.aim*b.r*1.25),pt(b.pos+b.aim*b.r*1.57),(239,242,255),1,cv.LINE_AA,tipLength=.45)
        return img
    def close(self):
        self.ctx.release()
