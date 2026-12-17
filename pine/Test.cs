using System;
using System.Windows.Forms;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Reflection;
using System.Diagnostics;
using System.IO;
namespace Pine{
class Test {
 [DllImport("user32.dll")]static extern bool SetProcessDPIAware();
 static BindingFlags flags=BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public;
 static object Get(object inst,string field){return inst.GetType().GetField(field,flags).GetValue(inst);}
 static object Call(object inst,string method,params object[] args){return inst.GetType().GetMethod(method,flags).Invoke(inst,args);}
 static void Mouse(Surface c,string type,double x,double y){
  float f=(float)Get(c,"F");
  Call(c,"OnMouse"+type,new MouseEventArgs(MouseButtons.Left,1,(int)(x*f),(int)(y*f),0));
 }
 static void Check(bool b,string msg){if(!b)throw new Exception(msg);Console.WriteLine("OK "+msg);}
 [STAThread]static void Main(){
  SetProcessDPIAware();Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
  using(var app=new Studio()){
   app.ClientSize=new Size(1160,782);app.CaptureUI("home.png");
   var demo=(Scene)Get(app,"scene");
   var fresh=new View();
   Export.Save("Tree.glb",2,demo,fresh,1,x=>{});
   System.Threading.Tasks.Task.Run(()=>Export.Save("Tree.gif",1,demo,fresh,1,x=>{},true)).GetAwaiter().GetResult();
   Export.Save("Tree.png",0,demo,fresh,1,x=>{});
   var read=Export.OpenTree("Tree.glb");
   Check(read.count==demo.count&&read.size==demo.size&&read.style==demo.style&&read.decal.Width==512,"default GLB readback");read.decal.Dispose();
   Mouse(app,"Down",300,350);Mouse(app,"Move",410,350);Mouse(app,"Up",410,350);
   View view=(View)Get(app,"view");Check(view.angle>40,"orbit");
   Mouse(app,"Down",1070,389);Mouse(app,"Up",1070,389);
   Check((int)Get(app,"style")==2,"switch style");
   Mouse(app,"Down",1110,528);Mouse(app,"Up",1110,528);
   Check((int)Get(app,"count")>40,"density");
   Call(app,"ZoomCenter",2.0);Check(view.zoom==2,"zoom");
   app.CaptureUI("zoom.png");
   Call(app,"Reset");Check(view.zoom==1&&view.angle==0,"reset");
   using(var d=new ShareDialog((Scene)Get(app,"scene"),view,1)){d.ClientSize=new Size(548,490);d.CaptureUI("share.png");Mouse(d,"Down",240,120);d.CaptureUI("share-gif.png");}
   using(var src=new Bitmap(820,570)){
    using(var g=Graphics.FromImage(src))using(var b=Art.Ginger()){
     g.Clear(Color.CornflowerBlue);g.FillEllipse(Brushes.LightGoldenrodYellow,160,35,500,500);g.DrawImage(b,190,65,440,440);
    }src.Save("sample.png",ImageFormat.Png);
   }
   var photo=Art.Load("sample.png");
   using(var ed=new CropDialog(photo)){
    ed.ClientSize=new Size(1000,680);ed.CaptureUI("before.png");
    for(int k=0;k<=128;k++){
     double a=k*Scene.Tau/128,r=206+Math.Sin(5*a)*5;
     Mouse(ed,k==0?"Down":k==128?"Up":"Move",381+Math.Cos(a)*r,345+Math.Sin(a)*r);
    }
    ed.CaptureUI("crop.png");var pic=(Bitmap)Get(ed,"preview");
    Check(pic.GetPixel(1,1).A==0&&pic.GetPixel(pic.Width/2,pic.Height/2).A==255,"mask");
    pic.Save("cut.png",ImageFormat.Png);
    using(var ren=new Renderer()){
     var s=new Scene(1,24,124,pic);
     using(var b=ren.Render(s,view,880,800))b.Save("custom.png",ImageFormat.Png);
     Export.Save("custom.glb",2,s,view,1,x=>{});
     var load=Export.OpenTree("custom.glb");Check(load.decal.Width==pic.Width&&load.decal.Height==pic.Height&&load.style==1&&load.size==124&&load.count==24,"custom GLB readback");
     load.decal.Dispose();Export.Save("custom.gif",1,s,view,1,x=>{});
    }
    Call(ed,"ClearCut");Check(Get(ed,"preview")==null,"clear");
    Mouse(ed,"Down",338,38);Mouse(ed,"Up",338,38);Mouse(ed,"Down",150,130);Mouse(ed,"Move",598,540);Mouse(ed,"Up",598,540);
    Check(Get(ed,"preview")!=null,"ellipse");
    Call(ed,"Full");Check(((Bitmap)Get(ed,"preview")).Width==1028,"whole image");
    ed.Close();Check(ed.result==null,"cancel leaves no replacement");
   }
   photo.Dispose();
   app.LoadPhoto("custom.glb");app.CaptureUI("reloaded.png");
   app.ClientSize=new Size(930,623);app.CaptureUI("small.png");
   app.ClientSize=new Size(1740,1173);app.CaptureUI("large.png");
  }
 }
}
}
