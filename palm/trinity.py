"""720p camera and separate low-resolution inference. No video recording or network output."""
import threading,time,traceback,tkinter as tk
import numpy as np, cv2 as cv
from PIL import Image,ImageTk
from collections import deque
from pathlib import Path
import mediapipe as mp
from tracking import Tracker
from palm import NAMES,Filter,model
from technique import Scene
clock=time.perf_counter
cv.setNumThreads(2)

def enhance(frame):
    low=cv.GaussianBlur(frame,(5,5),1.05)
    return cv.addWeighted(frame,1.31,low,-.33,2)

def recognize(detector,small,stamp):
    # The detector needs margin around fingers near the camera boundary.
    h,w=small.shape[:2]
    x,y=round(.15*w),round(.15*h)
    padded=cv.copyMakeBorder(small,y,y,x,x,cv.BORDER_REPLICATE)
    r=detector.recognize_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=padded),stamp)
    for hand in r.hand_landmarks:
        for p in hand:
            p.x=(p.x*(w+2*x)-x)/w
            p.y=(p.y*(h+2*y)-y)/h
            p.z*=1+2*x/w
    return r

class Engine:
    def __init__(self,size):
        self.size=size
        self.stop=threading.Event()
        self.event=threading.Event()
        self.latest=self.output=None
        self.error=''
        self.clear=self.launch=False
        self.hd=True
        self.use_gl=True;self.anime=False;self.guide=False;self.gl_error=False;self.light=1.
        self.scene=Scene()
        self.thread=threading.Thread(target=self.run,daemon=True)
        self.thread.start()
    def read(self):
        try:
            for backend in [cv.CAP_DSHOW,cv.CAP_MSMF]:
                for w,h in [(1280,720),(640,480)]:
                    if self.stop.is_set():return
                    cap=cv.VideoCapture(0,backend)
                    try:
                        if not cap.isOpened():continue
                        cap.set(6,cv.VideoWriter_fourcc(*'MJPG'))
                        cap.set(3,w);cap.set(4,h);cap.set(5,30)
                        while not self.stop.is_set():
                            ok,frame=cap.read()
                            if not ok:break
                            self.latest=(clock(),frame)
                            self.event.set()
                    except cv.error:continue
                    finally:cap.release()
            if not self.stop.is_set():self.error='摄像头不可用，请先关闭其他相机程序，再点击重试'
        except Exception as exc:self.error='相机连接失败  '+str(exc)[:90]
    def run(self):
        renderer=None
        reader=threading.Thread(target=self.read,daemon=True)
        reader.start()
        try:
            try:
                from lighting import Lighting
                renderer=Lighting()
            except Exception:
                self.gl_error=True
                traceback.print_exc()
            tracker=Tracker(Filter,NAMES)
            times=deque(maxlen=32)
            old=0;stamp=-1
            with model() as detector:
                while not self.stop.is_set():
                    self.event.wait(.08);self.event.clear()
                    pair=self.latest
                    if not pair or old==pair[0]:continue
                    t,src=pair
                    old=t
                    h,w=src.shape[:2]
                    frame=cv.cvtColor(cv.flip(src,1),cv.COLOR_BGR2RGB)
                    small=cv.resize(frame,(640,round(640*h/w)),interpolation=cv.INTER_LINEAR)
                    stamp=max(stamp+1,int(t*1000))
                    r=recognize(detector,small,stamp)
                    tracks=tracker.update(r,t,.55,False,(w,h))
                    if self.clear:
                        self.scene=Scene();self.clear=False
                    ratio=min(self.size[0]/w,self.size[1]/h)
                    if abs(ratio-1)>.001:frame=cv.resize(frame,(round(w*ratio),round(h*ratio)),interpolation=cv.INTER_LINEAR)
                    if self.hd:frame=enhance(frame)
                    self.scene.update(tracks,t,frame.shape[1],frame.shape[0],self.launch)
                    self.launch=False
                    if renderer is not None and self.use_gl:
                        try:
                            renderer.draw(frame,self.scene,t,tracks,self.light,self.guide,self.anime)
                        except Exception:
                            self.gl_error=True
                            traceback.print_exc()
                            renderer.close()
                            renderer=None
                            self.scene.draw(frame,t)
                    else:
                        self.scene.draw(frame,t)
                    times.append(t)
                    fps=(len(times)-1)/max(.001,t-times[0])
                    self.output=(t,frame,self.scene.text,f'{w} × {h}     {fps:.0f} FPS',len(tracks),self.scene.mode)
        except Exception as exc:
            traceback.print_exc()
            self.error='运行错误   '+str(exc)[:130]
        finally:
            self.stop.set();reader.join(.8);self.latest=None
            if renderer is not None:renderer.close()
    def close(self):
        self.stop.set();self.event.set()
        self.thread.join(.95)

BG='#090d19';SUB='#a4afcc'; WHITE='#eff4ff'
def run():
    root=tk.Tk()
    root.title('掌间    /    苍  ·  赫  ·  茈     ·     光影版')
    root.configure(bg=BG);root.resizable(False,False)
    scale=max(36,min(80,(root.winfo_screenwidth()-70)//16,(root.winfo_screenheight()-208)//9))
    w,h=scale*16,scale*9
    root.geometry(f'{w+32}x{h+160}')
    root.eval('tk::PlaceWindow . center')
    def label(x,y,txt,size=14,fg=SUB,bold=False):
        l=tk.Label(root,text=txt,bg=BG,fg=fg,font=('Microsoft YaHei UI',-size,'bold' if bold else 'normal'))
        l.place(x=x,y=y)
        return l
    label(15,10,'掌间',24,WHITE,True)
    label(91,18,'苍',16,'#64beff',True);label(128,18,'赫',16,'#ff747d',True);label(165,18,'茈',16,'#c99bff',True)
    state=label(max(204,w//2-130),18,'正在连接内置摄像头…',15,WHITE)
    stats=label(w-138,19,'',13)
    screen=tk.Label(root,text='正在打开摄像头…',fg=SUB,bg='#060711',font=('Microsoft YaHei UI',-17),wraplength=w-30,bd=0)
    screen.place(x=16,y=56,width=w,height=h)
    label(14,h+68,'单指伸出  ·  苍',15,'#65baff',True)
    label(159,h+68,'拇食指捏合  ·  赫',15,'#ff777d',True)
    label(325,h+68,'双球靠近  ·  茈',15,'#cfa6ff',True)
    label(14,h+112,'甩手或转向定住发射    ·    空格发射    ·    H 瞄准箭头    ·    M 风格    ·    R 重置    ·    Esc 退出',13)
    hd=tk.BooleanVar(value=True)
    def toggle():
        engine.hd=hd.get()
    tk.Checkbutton(root,variable=hd,text='画质增强',command=toggle,fg=WHITE,bg=BG,selectcolor='#222e46',activebackground=BG,activeforeground=WHITE,takefocus=False,font=('Microsoft YaHei UI',-14)).place(x=w-113,y=h+67)
    engine=Engine((w,h));stamp=0
    def mode(*args):
        if not engine.use_gl:engine.use_gl=True;engine.anime=False
        elif not engine.anime:engine.anime=True
        else:engine.use_gl=False;engine.anime=False
    def guide(*args):engine.guide=not engine.guide
    def spill(*args):
        engine.light={1.:1.65,1.65:0.,0.:1.}[engine.light]
    switch=tk.Button(root,text='光影版',command=mode,bg='#213350',fg='#b8e3ff',
        relief='flat',takefocus=False,bd=0,font=('Microsoft YaHei UI',-14))
    if w>=710:switch.place(x=w-224,y=h+66,width=94,height=30)
    fill=tk.Button(root,text='反光 · 标准',command=spill,bg='#213350',fg='#c0deff',
        relief='flat',takefocus=False,bd=0,font=('Microsoft YaHei UI',-14))
    if w>=824:fill.place(x=w-338,y=h+66,width=99,height=30)
    root.bind('m',mode);root.bind('M',mode);root.bind('h',guide);root.bind('H',guide)
    root.bind('l',spill);root.bind('L',spill)
    def reset(*args):
        nonlocal engine,stamp
        if engine.error:
            engine.close();engine=Engine((w,h));stamp=0;toggle()
            screen.config(text='正在连接…');button.config(text='重置')
        else:engine.clear=True
    button=tk.Button(root,text='重置',command=reset,bg='#26304c',fg=WHITE,relief='flat',bd=0,takefocus=False,font=('Microsoft YaHei UI',-14))
    button.place(x=w-90,y=h+108,width=100,height=32)
    def tick():
        nonlocal stamp
        out=engine.output
        if engine.error:
            state.config(text='连接失败');button.config(text='重试')
            screen.config(image='',text=engine.error)
        elif out and stamp!=out[0]:
            stamp,frame,txt,fps,_,_=out
            screen.photo=ImageTk.PhotoImage(Image.fromarray(frame))
            screen.config(image=screen.photo,text='')
            state.config(text=txt);stats.config(text=fps)
            switch.config(text='兼容模式' if engine.gl_error else '动画版' if engine.anime else '光影版' if engine.use_gl else '经典版')
            fill.config(text='反光 · '+{1.:'标准',0.:'关闭',1.65:'加强'}[engine.light])
        elif stamp and clock()-stamp>1.2:screen.config(image='',text='等待信号恢复')
        root.refresh_timer=root.after(6,tick)
    def close(*args):
        root.after_cancel(root.refresh_timer)
        engine.close();root.destroy()
    root.bind('<space>',lambda e:setattr(engine,'launch',True))
    root.bind('r',reset);root.bind('R',reset)
    root.bind('<Escape>',close)
    root.protocol('WM_DELETE_WINDOW',close)
    tick()
    root.mainloop()
if __name__=='__main__':run()

