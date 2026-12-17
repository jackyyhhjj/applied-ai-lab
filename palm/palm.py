import time, threading, traceback, socket
import numpy as np
from skeleton import packet, EDGES
from tracking import Tracker
from refine import Refiner
from learn import Learner
from tkinter import simpledialog
from pathlib import Path
import tkinter as tk

from collections import deque
from PIL import Image, ImageTk
import cv2
import mediapipe as mp

ROOT = Path(__file__).resolve().parent
NAMES = dict(Open_Palm='张开手掌', Closed_Fist='握拳', Victory='剪刀手',
             Thumb_Up='点赞', Thumb_Down='拇指向下', Pointing_Up='食指向上', ILoveYou='我爱你')
V = mp.tasks.vision
clock = time.perf_counter
cv2.setNumThreads(1)

def model():
    return V.GestureRecognizer.create_from_options(V.GestureRecognizerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=(ROOT/'gesture.task').read_bytes()),
        running_mode=V.RunningMode.VIDEO, num_hands=2,
        min_hand_detection_confidence=.55, min_hand_presence_confidence=.55,
        min_tracking_confidence=.5))

class Filter:
    def __init__(self):
        self.last = self.active = ''
        self.misses = self.streak = 0
        self.score = 0

    def update(self, label, score, threshold):
        confident = label in NAMES and (score < 0 or score >= threshold)
        self.streak = self.streak+1 if confident and label==self.last else int(confident)
        if self.streak >= (3 if score<0 else 2):
            self.active = label
        if self.active and self.active == label and (score<0 or score >= threshold - .09):
            self.misses, self.score = 0, score
        else:
            self.misses += 1
            if self.misses >= 2:
                self.active, self.score = '', 0
        self.last = label if confident else ''
        return self.active, self.score

SIDES=('Left','Right')
COLORS={'Left':(102,230,193),'Right':(136,178,255)}

ACTIONS={'near':'双手靠近','expand':'双手放大','shrink':'双手缩小','dual_pinch':'双手捏合'}
def draw(rgb,o,side):
    h,w=rgb.shape[:2]
    p=(o.im[:,:2]*[w,h]).astype(int)
    pred=o.source=='prediction'
    color=(255,197,82) if pred else COLORS[side]
    for a,b in EDGES:
        if pred:
            mid=(p[b]-p[a])/5
            for j in (0,2,4):
                cv2.line(rgb,tuple((p[a]+mid*j).astype(int)),tuple((p[a]+mid*(j+1)).astype(int)),color,2,cv2.LINE_AA)
        else:
            cv2.line(rgb,tuple(p[a]),tuple(p[b]),color,2,cv2.LINE_AA)
    for i,pt in enumerate(p):
        c=color if pred else (255,105,95) if o.flags[i] else (245,255,252)
        cv2.circle(rgb,tuple(pt),4 if i in (4,8,12,16,20) else 3,c,-1,cv2.LINE_AA)
    if o.pinching:
        cv2.circle(rgb,tuple((p[4]+p[8])//2),14,color,2,cv2.LINE_AA)

class Session:
    def __init__(self):
        self.stop = threading.Event()
        self.done = threading.Event()
        self.ready = threading.Event()
        self.latest = self.output = None
        self.error = ''
        self.mode, self.threshold, self.stream = "骨架", .55, True
        self.sent = None
        self.hold=True
        self.gpu=None
        self.loading=False
        self.failed=False
        self.request=None
        self.info=""
        self.learn=Learner()
        threading.Thread(target=self.run, daemon=True).start()

    def warm(self):
        try:
            engine=Refiner()
            if self.hold and not self.stop.is_set():self.gpu=engine
        except Exception:
            self.failed=True
            traceback.print_exc()
        finally:
            self.loading=False

    def read(self):
        for backend in (cv2.CAP_DSHOW,cv2.CAP_MSMF):
            if self.stop.is_set(): return
            cap = cv2.VideoCapture(0,backend)
            try:
                if not cap.isOpened(): continue
                cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
                cap.set(cv2.CAP_PROP_FPS,30)
                failures = 0
                while not self.stop.is_set():
                    ok, frame = cap.read()
                    if ok:
                        self.latest = (clock(), frame, time.time_ns())
                        self.ready.set()
                        failures = 0
                    else:
                        failures += 1
                        if failures >= 5: break
                        time.sleep(.05)
            except cv2.error:
                continue
            finally:
                cap.release()
        if not self.stop.is_set():
            self.error = '无法读取摄像头，请检查相机权限或关闭占用相机的程序。'
            self.stop.set()

    def run(self):
        reader = threading.Thread(target=self.read, daemon=True)
        reader.start()
        try:
            with model() as engine, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
                udp.setblocking(False)
                seq=0
                tracker = Tracker(Filter,NAMES)
                times = deque(maxlen=30)
                previous, stamp = 0,-1
                while not self.stop.is_set():
                    self.ready.wait(.08)
                    self.ready.clear()
                    pair = self.latest
                    if pair is None or pair[0] == previous:
                        continue
                    previous, frame, captured = pair
                    stamp = max(stamp+1,int(previous*1000))
                    rgb = cv2.cvtColor(cv2.flip(frame,1),cv2.COLOR_BGR2RGB)
                    start = clock()
                    r=engine.recognize_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb),stamp)
                    tracks=tracker.update(r,previous,self.threshold,self.hold)
                    if not self.hold:self.gpu=None
                    if self.hold and tracks and self.gpu is None and not self.loading and not self.failed:
                        self.loading=True
                        threading.Thread(target=self.warm,daemon=True).start()
                    gpu=self.gpu
                    if gpu and any(o.source=='prediction' for o in tracks.values()):
                        try:gpu.recover(rgb,tracks,tracker,previous)
                        except Exception:
                            traceback.print_exc()
                            self.gpu=None
                            self.failed=True
                    request=self.request
                    if request:self.request=None
                    custom,self.info=self.learn.update(tracks,previous,request)
                    ms=(clock()-start)*1000
                    seq+=1
                    if self.stream:
                        data=packet(seq,captured,rgb.shape[1::-1],tracks,tracker.action,custom)
                        try:
                            udp.sendto(data,('127.0.0.1',5055))
                            self.sent=True
                        except OSError:
                            self.sent=False
                    mode=self.mode
                    if mode=='骨架': rgb=cv2.rectangle(rgb,(0,0),(rgb.shape[1],rgb.shape[0]),(7,12,20),-1)
                    if mode!='原图':
                        for side,o in tracks.items(): draw(rgb,o,side)
                    times.append(clock())
                    fps = (len(times)-1)/max(.001,times[-1]-times[0])
                    self.output = previous,rgb,tracks,tracker.action,custom,fps,ms
        except Exception as exc:
            self.error = '启动失败  '+str(exc)[:120]
            traceback.print_exc()
        finally:
            self.stop.set()
            reader.join()
            self.latest = None
            self.done.set()

BG, PANEL, TEXT, SUB, MINT = '#10151e','#1a2230','#f4f6fc','#a8b6ca','#66e6c1'
class App:
    def __init__(self,root):
        self.root = root
        root.title('掌间   /   双手实时识别')
        root.configure(bg=BG)
        root.resizable(False,False)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind('<Escape>',lambda e:self.close())
        root.bind('<space>',lambda e:self.toggle())
        self.session = None
        self.stamp = self.count = 0
        self.visible = tk.StringVar(value="叠加")
        self.stream = tk.BooleanVar(value=True)
        self.level = tk.StringVar(value='均衡')
        def label(x,y,t,size=14,color=TEXT,bold=False,bg=BG):
            w=tk.Label(root,text=t,font=('Microsoft YaHei UI',-size,'bold' if bold else 'normal'),
                       fg=color,bg=bg,anchor='w',padx=0,pady=0)
            w.place(x=x,y=y)
            return w
        root.geometry('936x630')
        label(22,15,'掌间',25,MINT,True)
        label(92,23,'双手实时识别',15,SUB)
        self.hold=tk.BooleanVar(value=True)
        tk.Checkbutton(root,text='遮挡补偿',variable=self.hold,bg=BG,fg=TEXT,selectcolor=PANEL,
            activebackground=BG,activeforeground=MINT,font=('Microsoft YaHei UI',-14),command=self.options).place(x=536,y=19)
        tk.Button(root,text='学习动作',command=self.teach,bg=PANEL,fg=MINT,relief='flat',
            font=('Microsoft YaHei UI',-14),takefocus=False).place(x=428,y=17,width=96,height=34)
        self.backend=label(244,23,'正在加载',14,SUB)
        self.state=label(691,22,'●  正在连接',14,MINT)
        self.preview=tk.Label(root,bg='#070b11',fg=SUB,font=('Microsoft YaHei UI',-16),wraplength=520)
        self.preview.place(x=22,y=65,width=640,height=480)
        tk.Frame(root,bg=PANEL).place(x=680,y=65,width=234,height=480)
        self.cards={}
        for j,side in enumerate(SIDES):
            y=80+111*j
            color='#%02x%02x%02x'%COLORS[side]
            label(700,y,('●  左手' if j==0 else '●  右手'),15,color,True,PANEL)
            title=label(700,y+25,'等待入镜',25,TEXT,True,PANEL)
            conf=label(700,y+67,'',14,SUB,bg=PANEL)
            self.cards[side]=(title,conf,color)
            tk.Frame(root,bg='#344053').place(x=700,y=y+98,width=194,height=1)
        label(700,302,'支持的手势',14,SUB,bg=PANEL)
        self.rows={}
        for i,(k,n) in enumerate(NAMES.items()):
            self.rows[k]=label(700,332+i*29,'○   '+n,15,TEXT,bg=PANEL)
        self.metrics=label(22,552,'',14,SUB)
        for i,item in enumerate(['骨架','叠加','原图']):
            tk.Radiobutton(root,text=item,value=item,variable=self.visible,command=self.options,
                bg=BG,fg=TEXT,selectcolor=PANEL,activebackground=BG,activeforeground=MINT,
                font=('Microsoft YaHei UI',-14)).place(x=17+72*i,y=586)
        for i,item in enumerate(['灵敏','均衡','严格']):
            tk.Radiobutton(root,text=item,value=item,variable=self.level,command=self.options,
                bg=BG,fg=TEXT,selectcolor=PANEL,activebackground=BG,activeforeground=MINT,
                font=('Microsoft YaHei UI',-14)).place(x=263+70*i,y=586)
        self.udp=tk.Checkbutton(root,text='本机 UDP 5055',variable=self.stream,bg=BG,fg=TEXT,selectcolor=PANEL,
            activebackground=BG,activeforeground=MINT,font=('Microsoft YaHei UI',-14),command=self.options)
        self.udp.place(x=503,y=586)
        self.button=tk.Button(root,command=self.toggle,relief='flat',bd=0,bg=MINT,fg=BG,
                              font=('Microsoft YaHei UI',-16,'bold'),takefocus=False)
        self.button.place(x=680,y=563,width=234,height=48)
        self.toggle()
        self.poll()

    def teach(self):
        s=self.session
        if not s or s.learn.record or s.stop.is_set():return
        name=simpledialog.askstring('学习动作','输入动作名（最多 8 个字）。确认后准备 2 秒，随后做 1.6 秒动作。\n请保持同一只手或双手入镜。模板仅存于本次相机会话，同名会替换。',parent=self.root)
        if name and name.strip() and self.session is s:
            s.request=name.strip()[:8]

    def options(self):
        if self.session:
            self.session.hold=self.hold.get()
            self.session.mode=self.visible.get()
            self.session.stream=self.stream.get()
            self.session.threshold={'灵敏':.45,'均衡':.55,'严格':.68}[self.level.get()]

    def display(self,tracks=None):
        tracks=tracks or {}
        for side,(title,conf,color) in self.cards.items():
            o=tracks.get(side)
            if o is None:
                title.config(text='等待入镜',fg=SUB)
                conf.config(text='—')
            elif o.source=='prediction':
                title.config(text='位置预测',fg='#ffc552')
                conf.config(text=f'遮挡或丢失   {o.age} ms')
            else:
                title.config(text='捏合' if o.pinching else NAMES.get(o.gesture,'跟踪中'),fg=color)
                text='GPU 局部恢复' if o.source=='roi' else '辅助分类' if o.prob<0 else f'置信度  {o.prob:.0%}' if o.gesture else '21 点跟踪'
                if o.flags.any():text+='   ·   局部不稳'
                conf.config(text=text)
        for k,row in self.rows.items():
            active=[side for side in SIDES if side in tracks and tracks[side].gesture==k and not tracks[side].pinching]
            color=self.cards[active[0]][2] if len(active)==1 else TEXT
            row.config(text=('●   ' if active else '○   ')+NAMES[k]+('   ·   双手' if len(active)==2 else ''),fg=color)

    def clear(self,text):
        self.preview.config(image='',text=text)
        self.photo=None
        self.metrics.config(text='')
        self.backend.config(text='')
        self.display()

    def toggle(self):
        if self.session:
            self.session.stop.set()
            self.button.config(state='disabled')
            self.clear('正在关闭摄像头')
        else:
            self.clear('正在连接内置摄像头…')
            self.state.config(text='●  正在连接')
            self.button.config(text='关闭摄像头',state='normal')
            self.session=Session()
            self.options()

    def poll(self):
        s=self.session
        if s and s.done.is_set():
            self.clear(s.error or '摄像头已关闭')
            self.state.config(text='●  连接失败' if s.error else '○  已暂停')
            self.session=None
            self.button.config(text='打开摄像头',state='normal')
        elif s and not s.stop.is_set() and s.output:
            t,rgb,tracks,action,custom,fps,ms=s.output
            if t!=self.stamp:
                self.stamp=t
                self.udp.config(fg='#ff9360' if s.sent is False else TEXT)
                self.count+=1
                im=Image.fromarray(rgb)
                if im.size!=(640,480): im.thumbnail((640,480))
                self.photo=ImageTk.PhotoImage(im)
                self.preview.config(image=self.photo,text='')
                self.state.config(text='●  '+(s.info or custom or ACTIONS.get(action,'实时识别')))
                self.backend.config(text=('GPU 局部恢复就绪' if s.gpu else 'GPU 加载中' if s.loading else 'CPU 跟踪') if s.hold else '遮挡补偿已关闭')
                self.display(tracks)
                n=sum(o.source!='prediction' for o in tracks.values())
                desc=f'{21*n} 点跟踪' if n else '请将手放入画面'
                if len(tracks)>n:desc=f'{21*n} 点跟踪   ·   {21*(len(tracks)-n)} 点预测'
                self.metrics.config(text=f'{fps:.1f} FPS      处理 {ms:.1f} ms      '+desc)
            elif clock()-t>1 and self.photo:
                self.clear('等待摄像头恢复信号')
                self.state.config(text='○  信号中断')
        self.poll_id=self.root.after(6,self.poll)

    def close(self):
        self.root.after_cancel(self.poll_id)
        if self.session:
            self.session.stop.set()
            self.session.done.wait(.6)
        self.root.destroy()

if __name__=='__main__':
    App(tk.Tk()).root.mainloop()


