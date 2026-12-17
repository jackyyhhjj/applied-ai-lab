using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Collections.Generic;
namespace Pine {
static class Art {
 public static Color Hex(int i){return Color.FromArgb(255,(i>>16)&255,(i>>8)&255,i&255);}
 public static GraphicsPath Round(RectangleF r,float radius){
  GraphicsPath path=new GraphicsPath();float d=radius*2;
  if(d<=0){path.AddRectangle(r);return path;}
  path.AddArc(r.Left,r.Top,d,d,180,90);path.AddArc(r.Right-d,r.Top,d,d,270,90);
  path.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);path.AddArc(r.Left,r.Bottom-d,d,d,90,90);path.CloseFigure();return path;
 }
 public static Bitmap Ginger(){
  Bitmap b=new Bitmap(512,512);
  using(Graphics g=Graphics.FromImage(b)){
   g.SmoothingMode=SmoothingMode.AntiAlias;
   for(int j=0;j<3;j++){
    int t=new[]{21,9,0}[j];Color c=Hex(new[]{0xfff1cf,0x8c4016,0xd78b42}[j]);
    using(var f=new SolidBrush(c))using(var pen=new Pen(f,91+t)){
     pen.StartCap=pen.EndCap=LineCap.Round;
     g.DrawLine(pen,108,219,404,219);
     g.DrawLine(pen,246,281,161,430);g.DrawLine(pen,266,281,351,430);
     g.FillEllipse(f,154-t/2,22-t/2,204+t,194+t);
     g.FillEllipse(f,177-t/2,166-t/2,158+t,195+t);
    }
   }
   using(Pen p=new Pen(Hex(0xfff2ce),13)){
    g.DrawArc(p,216,106,80,48,9,162);
    for(int i=0;i<2;i++){
     g.FillEllipse(Brushes.SaddleBrown,207+76*i,86,21,26);
     g.DrawLines(p,new Point[]{new Point(123+i*250,177),new Point(135+i*250,201),new Point(115+i*250,225),new Point(133+i*250,260)});
     g.DrawLine(p,146+i*168,370+i*42,219+i*168,412-i*42);
    }
   }
   using(var br=new SolidBrush(Hex(0xc51c31))){
    g.FillPolygon(br,new Point[]{new Point(194,176),new Point(318,231),new Point(318,176),new Point(194,231)});
    g.FillEllipse(br,238,186,36,36);
   }
   g.FillEllipse(Brushes.White,242,245,28,28);g.FillEllipse(Brushes.White,242,297,28,28);
  }return b;
 }
 public static Bitmap Load(string filename){
  try{return Standard(filename);}
  catch(ArgumentException){return WindowsDecoder(filename);}
  catch(OutOfMemoryException){return WindowsDecoder(filename);}
 }
 static Bitmap WindowsDecoder(string file){
  using(var fs=File.OpenRead(file)){
   var source=System.Windows.Media.Imaging.BitmapDecoder.Create(fs,System.Windows.Media.Imaging.BitmapCreateOptions.IgnoreColorProfile,System.Windows.Media.Imaging.BitmapCacheOption.OnLoad).Frames[0];
   var encoder=new System.Windows.Media.Imaging.PngBitmapEncoder();
   encoder.Frames.Add(source);
   using(var stream=new MemoryStream()){
    encoder.Save(stream);stream.Position=0;
    using(var b=Image.FromStream(stream))return Limit(b);
   }
  }
 }
 static Bitmap Standard(string filename){
  using(var s=File.OpenRead(filename))using(Image src=Image.FromStream(s,true,false)){
   if(Array.IndexOf(src.PropertyIdList,274)>=0){
    int t=src.GetPropertyItem(274).Value[0];
    if(t>=2&&t<=8)src.RotateFlip((RotateFlipType)new int[]{0,0,4,2,6,5,1,7,3}[t]);
   }
   return Limit(src);
  }
 }
 public static Bitmap Limit(Image src){
  double s=Math.Min(1,4096.0/Math.Max(src.Width,src.Height));
  Bitmap b=new Bitmap(Math.Max(1,(int)(src.Width*s)),Math.Max(1,(int)(src.Height*s)));
  using(Graphics g=Graphics.FromImage(b)){g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.DrawImage(src,new Rectangle(0,0,b.Width,b.Height));}return b;
 }
 public static Bitmap Cut(Bitmap src,GraphicsPath path){
  RectangleF area=RectangleF.Intersect(path.GetBounds(),new RectangleF(0,0,src.Width,src.Height));
  if(area.Width<1||area.Height<1)return null;
  float f=Math.Min(2,1024/Math.Max(area.Width,area.Height));
  int w=(int)Math.Ceiling(area.Width*f)+4,h=(int)Math.Ceiling(area.Height*f)+4;
  Bitmap b=new Bitmap(w,h);
  using(Graphics g=Graphics.FromImage(b))using(var p=(GraphicsPath)path.Clone())using(var tr=new Matrix(f,0,0,f,2-area.X*f,2-area.Y*f)){
   p.Transform(tr);g.SmoothingMode=SmoothingMode.AntiAlias;
   using(TextureBrush br=new TextureBrush(src,WrapMode.Clamp)){
    br.Transform=tr;g.SetClip(new RectangleF(2,2,area.Width*f,area.Height*f));g.FillPath(br,p);
   }
  }
  if(!HasPixels(b)){b.Dispose();return null;}return b;
 }
 static unsafe bool HasPixels(Bitmap b){
  var data=b.LockBits(new Rectangle(0,0,b.Width,b.Height),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
  try{for(int y=0;y<b.Height;y++){byte* row=(byte*)data.Scan0+y*data.Stride;for(int x=0;x<b.Width;x++)if(row[x*4+3]>30)return true;}}finally{b.UnlockBits(data);}return false;
 }
 public static void IconFile(){
  using(Bitmap b=new Bitmap(64,64))using(Graphics g=Graphics.FromImage(b)){
   g.SmoothingMode=SmoothingMode.AntiAlias;using(var p=Round(new RectangleF(0,0,64,64),15))using(var br=new SolidBrush(Hex(0x103833)))g.FillPath(br,p);
   using(var p=new Pen(Hex(0xffd389),4)){
    p.LineJoin=LineJoin.Round;
    g.DrawLines(p,new Point[]{new Point(32,15),new Point(19,33),new Point(25,33),new Point(13,49),new Point(51,49),new Point(39,33),new Point(45,33),new Point(32,15)});
    g.DrawLine(p,32,49,32,56);g.FillEllipse(p.Brush,27,7,10,10);
   }
   using(Icon icon=Icon.FromHandle(b.GetHicon()))using(var outp=File.Create("Pine.ico"))icon.Save(outp);
  }
 }
}
}
