using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Collections.Generic;
namespace Pine {
class View {
 public double angle,zoom=1,px,py,phase;
 public bool snow=true,lights=true;
 public View Copy(){return (View)MemberwiseClone();}
 public double Scale(int w,int h){return Math.Min(h/7.3,w/5.45)*zoom;}
 public void Reset(){angle=px=py=0;zoom=1;}
}
unsafe class Renderer:IDisposable {
 const string GL="opengl32.dll";
 [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern IntPtr CreateWindowEx(int e,string cls,string title,uint style,int x,int y,int w,int h,IntPtr p,IntPtr m,IntPtr app,IntPtr param);
 [DllImport("user32.dll")]static extern IntPtr GetDC(IntPtr wnd);
 [DllImport("user32.dll")]static extern int ReleaseDC(IntPtr wnd,IntPtr dc);
 [DllImport("user32.dll")]static extern bool DestroyWindow(IntPtr wnd);
 [DllImport("gdi32.dll")]static extern int ChoosePixelFormat(IntPtr dc,byte[] pfd);
 [DllImport("gdi32.dll")]static extern bool SetPixelFormat(IntPtr dc,int i,byte[] pfd);
 [DllImport(GL)]static extern IntPtr wglCreateContext(IntPtr dc);
 [DllImport(GL)]static extern bool wglDeleteContext(IntPtr rc);
 [DllImport(GL)]static extern bool wglMakeCurrent(IntPtr dc,IntPtr rc);
 [DllImport(GL)]static extern void glViewport(int x,int y,int w,int h);
 [DllImport(GL)]static extern void glClear(int mask);
 [DllImport(GL)]static extern void glEnable(int t);
 [DllImport(GL)]static extern void glDisable(int t);
 [DllImport(GL)]static extern void glBlendFunc(int f,int t);
 [DllImport(GL)]static extern void glAlphaFunc(int f,float v);
 [DllImport(GL)]static extern void glDepthMask(byte b);
 [DllImport(GL)]static extern void glLoadIdentity();
 [DllImport(GL)]static extern void glOrtho(double x,double X,double y,double Y,double z,double Z);
 [DllImport(GL)]static extern void glRotated(double a,double x,double y,double z);
 [DllImport(GL)]static extern void glTranslated(double x,double y,double z);
 [DllImport(GL)]static extern void glBindTexture(int t,int id);
 [DllImport(GL)]static extern void glTexParameteri(int t,int par,int val);
 [DllImport(GL)]static extern void glTexImage2D(int t,int lvl,int fmt,int w,int h,int border,int form,int type,IntPtr data);
 [DllImport(GL)]static extern void glEnableClientState(int a);
 [DllImport(GL)]static extern void glVertexPointer(int n,int type,int stride,void* ptr);
 [DllImport(GL)]static extern void glColorPointer(int n,int type,int stride,void* ptr);
 [DllImport(GL)]static extern void glTexCoordPointer(int n,int type,int stride,void* ptr);
 [DllImport(GL)]static extern void glDrawArrays(int mode,int start,int count);
 [DllImport(GL)]static extern void glReadPixels(int x,int y,int w,int h,int fmt,int type,IntPtr data);
 const int texture=3553,depth=2929,blend=3042,alpha=3008;
 IntPtr wnd,dc,rc;
 Bitmap prev;
 int skyStyle=-1;
 public Renderer(){
  wnd=CreateWindowEx(0,"STATIC","",0x80000000,0,0,2048,2048,IntPtr.Zero,IntPtr.Zero,IntPtr.Zero,IntPtr.Zero);
  dc=GetDC(wnd);byte[] p=new byte[40];p[0]=40;p[2]=1;p[4]=37;p[9]=32;p[16]=8;p[23]=24;
  int i=ChoosePixelFormat(dc,p);
  if(i==0||!SetPixelFormat(dc,i,p)||(rc=wglCreateContext(dc))==IntPtr.Zero||!wglMakeCurrent(dc,rc))throw new Exception("无法启动三维预览，请检查 Windows 显卡驱动。");
  glEnableClientState(32884);glEnableClientState(32886);glEnableClientState(32888);
  using(Bitmap b=Glow(0))Upload(1,b);
  using(Bitmap b=Glow(1))Upload(2,b);
  using(Bitmap b=Glow(2))Upload(3,b);
 }
 static Bitmap Glow(int mode) {
  Bitmap b=new Bitmap(128,128);
  for(int x=0;x<128;x++)for(int y=0;y<128;y++){
   double u=(x-63.5)/64,v=(y-63.5)/64,d=Math.Sqrt(u*u+v*v);
   double a=mode==2?Math.Max(0,1-d*d):mode==1?Math.Exp(-3.4*d*d):Math.Exp(-4*d)+.7*Math.Exp(-62*d*d)+.27*Math.Exp(-55*Math.Abs(u*v)*5-5*d);
   b.SetPixel(x,y,Color.FromArgb((int)(255*Math.Min(1,Math.Max(0,a*(1-Math.Pow(d,6))))),255,255,255));
  }return b;
 }
 void Upload(int id,Bitmap b){
  glBindTexture(texture,id);
  glTexParameteri(texture,10241,9729);glTexParameteri(texture,10240,9729);
  glTexParameteri(texture,10242,33071);glTexParameteri(texture,10243,33071);
  BitmapData d=b.LockBits(new Rectangle(0,0,b.Width,b.Height),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
  glTexImage2D(texture,0,6408,b.Width,b.Height,0,32993,5121,d.Scan0);b.UnlockBits(d);
  if(id==4){
   int w=b.Width,h=b.Height,level=0;
   while(w>1||h>1){
    w=Math.Max(1,w/2);h=Math.Max(1,h/2);level++;
    using(Bitmap mip=new Bitmap(w,h)){
     using(Graphics g=Graphics.FromImage(mip)){g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.PixelOffsetMode=PixelOffsetMode.Half;g.DrawImage(b,new Rectangle(0,0,w,h));}
     d=mip.LockBits(new Rectangle(0,0,w,h),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
     glTexImage2D(texture,level,6408,w,h,0,32993,5121,d.Scan0);mip.UnlockBits(d);
    }
   }
   glTexParameteri(texture,10241,9987);
  }
 }
 void Draw(Vert[] arr,int id){
  if(id>0){glEnable(texture);glBindTexture(texture,id);}else glDisable(texture);
  fixed(Vert* v=arr) {
   glVertexPointer(3,5126,24,v);glColorPointer(4,5121,24,(byte*)v+12);glTexCoordPointer(2,5126,24,(byte*)v+16);
   glDrawArrays(4,0,arr.Length);
  }
 }
 static uint Tint(int rgb,double a){return (Mesh.C(rgb,1)&0xffffff)|((uint)(Math.Min(1,Math.Max(0,a))*255)<<24);}
 void Camera(int w,int h,View v){
  glLoadIdentity();double s=v.Scale(w,h),x=w/(s*2),y=h/(s*2);
  glOrtho(-x,x,y,-y,-15,15);
  glTranslated(v.px,-2.52+v.py,0);
  glRotated(8,1,0,0);glRotated(v.angle,0,1,0);
 }
 public Bitmap Render(Scene scene,View v,int w,int h){
  if(w<1||h<1||w>2048||h>2048)throw new ArgumentException("渲染尺寸超出范围。");
  if(!wglMakeCurrent(dc,rc))throw new Exception("显卡上下文不可用。");
  if(prev!=scene.decal){Upload(4,scene.decal);prev=scene.decal;}
  if(skyStyle!=scene.style){using(Bitmap b=Backdrop(scene.style))Upload(5,b);skyStyle=scene.style;}
  glViewport(0,0,w,h);glClear(16640);
  glLoadIdentity();glDisable(depth);glDisable(blend);
  Mesh m=new Mesh();m.Pic(new V(),V.X,V.Up*(-1),0xffffffff);Draw(m.data.ToArray(),5);
  Camera(w,h,v);
  glEnable(blend);glBlendFunc(770,771);
  m=new Mesh();m.Pic(new V(0,-.018,0),V.X*2.68,V.Z*(-3.6),Tint(0x030915,.94));Draw(m.data.ToArray(),2);
  glEnable(depth);glDisable(blend);
  Draw(scene.solid.array,0);
  glEnable(alpha);glAlphaFunc(516,.11f);glEnable(blend);Draw(scene.art.array,4);glDisable(alpha);
  glDepthMask(0);glBlendFunc(770,1);
  double rad=-v.angle*Math.PI/180;
  V dx=V.R(rad+Math.PI*.5),dy=V.Up*.99027-V.R(rad)*.13917,front=V.R(rad)*.99027+V.Up*.13917;
  m=new Mesh();
  if(v.lights){
   int k=0;
   foreach(V p in scene.lights) {
    double t=.5+.5*Math.Sin(v.phase*Scene.Tau*(2+k%4)+k*2.12),r=.116+.099*t;
    m.Pic(p+front*.043,dx*r,dy*r,Tint(scene.style==1?0x9eeaff:0xffb635,.44+t*.42));
    m.Pic(p+front*.046,dx*.056,dy*.056,Tint(0xfff6bb,.9));k++;
   }
   double f=.84+.15*Math.Sin(v.phase*Scene.Tau*3);
   m.Pic(V.Up*5.285+front*.162,dx*.89,dy*.89,Tint(0xffb238,f*.72));
   m.Pic(V.Up*5.285+front*.166,dx*.37,dy*.37,Tint(0xffdf70,f));
   Draw(m.data.ToArray(),1);
  }
  glDisable(depth);glDepthMask(1);
  if(v.snow){
   glLoadIdentity();glOrtho(0,w,h,0,-1,1);m=new Mesh();Random r=new Random(168);
   for(int i=0;i<170;i++) {
    double x=r.NextDouble(),y=r.NextDouble(),s=.8+Math.Pow(r.NextDouble(),3)*3.1;
    double yy=((y+v.phase*(1+i%2))%1)*(h+16)-8;
    double xx=x*w+Math.Sin(v.phase*Scene.Tau+i)*s*5;
    s*=h/810.0;
    m.Pic(new V(xx,yy,0),V.X*s,V.Up*s,Tint(0xeaf9ff,.26+r.NextDouble()*.54));
   }
   Draw(m.data.ToArray(),3);
  }
  Bitmap res=new Bitmap(w,h,PixelFormat.Format32bppRgb);
  BitmapData bd=res.LockBits(new Rectangle(0,0,w,h),ImageLockMode.WriteOnly,PixelFormat.Format32bppRgb);
  glReadPixels(0,0,w,h,32993,5121,bd.Scan0);res.UnlockBits(bd);return res;
 }
 static Color MeshColor(Color c,int light){return Color.FromArgb(c.R+light,c.G+light,c.B+light);}
 static Bitmap Backdrop(int style){
  Bitmap b=new Bitmap(1320,1320);
  using(Graphics g=Graphics.FromImage(b)){
   g.SmoothingMode=SmoothingMode.AntiAlias;
   Color sky=Color.FromArgb(new[]{0x090f20,0x091631,0x200f25}[style]|unchecked((int)0xff000000));
   Color low=Color.FromArgb(new[]{0x295157,0x445e93,0x81435a}[style]|unchecked((int)0xff000000));
   using(var br=new LinearGradientBrush(new Rectangle(0,0,1320,1321),sky,low,90f))g.FillRectangle(br,0,0,1320,1320);
   Random random=new Random(89);
   for(int i=0;i<620;i++){
    int x=random.Next(1320),y=random.Next(1120),s=random.Next(1,4);
    using(var brush=new SolidBrush(Color.FromArgb(random.Next(40,176),233,251,255)))g.FillEllipse(brush,x,y,s,s);
    if(i%22==0)using(var pen=new Pen(Color.FromArgb(135,255,227,159),1.5f)){g.DrawLine(pen,x-5,y,x+5,y);g.DrawLine(pen,x,y-7,x,y+7);}
   }
   for(int layer=0;layer<3;layer++){
    using(var brush=new SolidBrush(Color.FromArgb(70+layer*41,sky))){
     for(int x=-50;x<1380;x+=random.Next(15,45)){
      float y=1170+layer*20;
      float h=random.Next(100,390)*(float)(.53+Math.Abs(x-660)/970.0);
      for(int j=0;j<7;j++){
       float tip=y-h+j*h*.116f,span=h*(.051f+j*.022f);
       g.FillPolygon(brush,new PointF[]{new PointF(x,tip),new PointF(x-span,tip+h*.34f),new PointF(x+span,tip+h*.34f)});
      }
     }
    }
   }
   for(int i=0;i<100;i++){
    int x=random.Next(1320),y=random.Next(963,1170),sz=random.Next(3,12);
    for(int j=5;j>=1;j--){
     float f=sz*j*.5f;
     using(var br=new SolidBrush(Color.FromArgb(j==1?random.Next(50,200):12,255,217,143)))g.FillEllipse(br,x-f,y-f,2*f,2*f);
    }
   }
   using(var br=new LinearGradientBrush(new Rectangle(0,1060,1320,270),Color.FromArgb(225,MeshColor(low,65)),sky,90f)){
    g.FillEllipse(br,-1000,1100,3200,1100);
   }
  }return b;
 }
 public void Dispose(){wglMakeCurrent(IntPtr.Zero,IntPtr.Zero);if(rc!=IntPtr.Zero)wglDeleteContext(rc);ReleaseDC(wnd,dc);DestroyWindow(wnd);}
}
}
