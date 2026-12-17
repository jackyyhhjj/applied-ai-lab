from orb import *
import palm as p
import tkinter as tk
from PIL import Image,ImageTk

class Preview(p.Session):
    def read(self):
        self.stream=False
        self.hold=False
        self.mode='原图'
        super().read()

def run():
    root=tk.Tk()
    root.title('掌间    /    指尖特效试映')
    root.configure(bg='#0b101a')
    root.resizable(False,False)
    screen=tk.Label(root,bg='#060911',fg='#c9d6ef',font=('Microsoft YaHei UI',-17),text='正在打开摄像头…',wraplength=610)
    screen.place(x=20,y=62,width=640,height=480)
    root.geometry('680x647')
    tk.Label(root,text='指尖凝聚',bg='#0b101a',fg='white',font=('Microsoft YaHei UI',-23,'bold')).place(x=18,y=12)
    msg=tk.Label(root,bg='#0b101a',fg='#afbdd5',font=('Microsoft YaHei UI',-15))
    msg.place(x=302,y=20,width=360)
    tk.Label(root,text='1 – 4   切换效果          空格   重新蓄力          Esc   退出         ·         仅本机预览',bg='#0b101a',fg='#98aac6',font=('Microsoft YaHei UI',-13)).place(x=20,y=610,width=640)
    buttons=[]
    def select(j):
        nonlocal trigger,choice
        trigger=Trigger()
        choice=j
        for i,b in enumerate(buttons):
            b.config(bg=('#%02x%02x%02x'%PALETTE[i]) if i==j else '#1c2638',fg='#060d1b' if i==j else '#dbe4ff')
    trigger=Trigger()
    choice=0
    for i,name in enumerate(TITLES):
        b=tk.Button(root,text='ABCD'[i]+'   '+name,font=('Microsoft YaHei UI',-16,'bold'),relief='flat',bd=0,command=lambda j=i:select(j),takefocus=False)
        b.place(x=20+i*162,y=556,width=154,height=43)
        buttons.append(b)
        root.bind(str(i+1),lambda e,j=i:select(j))
    select(0)
    s=Preview()
    stamp=0
    def close(*args):
        s.stop.set()
        s.done.wait(.8)
        root.destroy()
    def tick():
        nonlocal stamp
        if s.error:
            screen.config(text=s.error,image='')
            return
        if s.output and s.output[0]!=stamp:
            stamp,rgb,tracks,_,_,fps,_=s.output
            params=trigger.step(tracks,stamp,rgb.shape)
            frame=rgb.copy()
            if params:composite(frame,choice,stamp,*params)
            msg.config(text=f'{fps:.0f} FPS     '+trigger.status)
            screen.photo=ImageTk.PhotoImage(Image.fromarray(frame))
            screen.config(image=screen.photo)
        elif stamp and p.clock()-stamp>1:
            screen.config(text='信号中断',image='')
        root.after(7,tick)
    root.bind('<Escape>',close)
    root.bind('<space>',lambda e:select(choice))
    root.protocol('WM_DELETE_WINDOW',close)
    tick()
    root.mainloop()
if __name__=='__main__':run()
