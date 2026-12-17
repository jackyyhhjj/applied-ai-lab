using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Windows.Forms;
using System.IO;
using System.Media;
using System.Runtime.InteropServices;
namespace Pine{
class Bell:IDisposable{
 SoundPlayer player;
 MemoryStream wave;
 public Bell(){
  wave=new MemoryStream();BinaryWriter w=new BinaryWriter(wave);
  int rate=22050,n=(int)(rate*1.38);
  w.Write(0x46464952);w.Write(n*2+36);w.Write(0x45564157);w.Write(0x20746d66);w.Write(16);w.Write((short)1);w.Write((short)1);w.Write(rate);w.Write(rate*2);w.Write((short)2);w.Write((short)16);w.Write(0x61746164);w.Write(n*2);
  double[] notes={783.99,987.77,1174.66,1567.98};
  for(int i=0;i<n;i++){
   double a=0;
   for(int k=0;k<notes.Length;k++){
    double t=(double)i/rate-k*.116;if(t<0)continue;
    double v=t*Scene.Tau*notes[k];
    a+=(Math.Sin(v)+.31*Math.Sin(v*2.006)+.10*Math.Sin(v*3.994))*Math.Exp(-5*t)*Math.Min(1,180*t);
   }
   w.Write((short)(a*4800));
  }
  wave.Position=0;player=new SoundPlayer(wave);
 }
 public void Play(){try{player.Play();}catch{}}
 public void Dispose(){player.Dispose();wave.Dispose();}
}
class Surface:Form {
 protected const int Gold=0xffd38b,White=0xf4f7f5,Muted=0xa3b9b9,Bg=0x101d23,Panel=0x14242b,Line=0x2d4045,Hover=0x294249,Black=0x112227;
 protected float W,H,F;
 protected Graphics g;
 protected PointF mouse=new PointF(-1,-1);
 class Hit{public RectangleF r;public Action click;public Cursor cursor;public string label;}
 List<Hit> hits=new List<Hit>();int focusHit=-1;
 ToolTip tip=new ToolTip{InitialDelay=500,ReshowDelay=250,ShowAlways=true};
 string lastTip="";
 Dictionary<string,Font> fonts=new Dictionary<string,Font>();
 protected Surface(string title,int width,int height,bool dialog){
  Text=title;AutoScaleMode=AutoScaleMode.None;DoubleBuffered=true;ResizeRedraw=true;KeyPreview=true;BackColor=Art.Hex(Bg);
  Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
  StartPosition=dialog?FormStartPosition.CenterParent:FormStartPosition.CenterScreen;
  if(dialog){MinimizeBox=MaximizeBox=false;ShowInTaskbar=false;FormBorderStyle=FormBorderStyle.FixedDialog;}
  Rectangle bounds=Screen.FromPoint(Cursor.Position).WorkingArea;
  float dpi;using(var screen=Graphics.FromHwnd(IntPtr.Zero))dpi=screen.DpiX/96f;
  float scale=Math.Min(Math.Max(1,dpi),Math.Min((float)(bounds.Width-64)/width,(float)(bounds.Height-96)/height));
  ClientSize=new Size((int)(width*scale),(int)(height*scale));
  if(!dialog)MinimumSize=new Size(Math.Min(900,bounds.Width-36),Math.Min(640,bounds.Height-36));
  BaseW=width;BaseH=height;Measure();
 }
 int BaseW,BaseH;
 void Measure(){
  F=Math.Max(.1f,Math.Min((float)ClientSize.Width/BaseW,(float)ClientSize.Height/BaseH));
  W=ClientSize.Width/F;H=ClientSize.Height/F;
 }
 protected override void OnPaintBackground(PaintEventArgs e){}
 protected override void OnPaint(PaintEventArgs e){
  if(ClientSize.Width<1||ClientSize.Height<1)return;
  Measure();g=e.Graphics;g.Clear(Art.Hex(Bg));g.ScaleTransform(F,F);g.SmoothingMode=SmoothingMode.AntiAlias;
  g.TextRenderingHint=TextRenderingHint.ClearTypeGridFit;
  hits.Clear();PaintUI();
  if(focusHit>=0&&focusHit<hits.Count){var a=hits[focusHit].r;a.Inflate(2,2);Box(a,-1,7,Gold);}
 }
 protected virtual void PaintUI(){}
 protected PointF At(MouseEventArgs e){return new PointF(e.X/F,e.Y/F);}
 protected static RectangleF R(float x,float y,float w,float h){return new RectangleF(x,y,w,h);}
 protected void Box(RectangleF r,int fill,float radius=0,int border=-1,int opacity=255){
  using(var path=Art.Round(r,radius)){
   if(fill>=0)using(var b=new SolidBrush(Color.FromArgb(opacity,Art.Hex(fill))))g.FillPath(b,path);
   if(border>=0)using(var p=new Pen(Art.Hex(border),1.2f))g.DrawPath(p,path);
  }
 }
 protected void Stroke(float x,float y,float r,float b,int col=Line,float thick=1){
  using(Pen p=new Pen(Art.Hex(col),thick)){p.StartCap=p.EndCap=LineCap.Round;g.DrawLine(p,x,y,r,b);}
 }
 protected void Dot(float x,float y,float r,int color){
  using(var b=new SolidBrush(Art.Hex(color)))g.FillEllipse(b,x-r,y-r,r*2,r*2);
 }
 protected void Label(string text,RectangleF r,float size=14,int color=White,bool bold=false,int align=0,string family="Microsoft YaHei UI"){
  string k=size+"-"+bold+family;Font font;
  if(!fonts.TryGetValue(k,out font))fonts[k]=font=new Font(family,size,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel);
  using(var format=new StringFormat{Alignment=(StringAlignment)align,LineAlignment=StringAlignment.Center,Trimming=StringTrimming.EllipsisCharacter,FormatFlags=StringFormatFlags.NoWrap})
  using(var b=new SolidBrush(Art.Hex(color)))g.DrawString(text,font,b,r,format);
 }
 protected void IconText(string code,RectangleF r,float size=17,int color=White){Label(code,r,size,color,false,1,"Segoe MDL2 Assets");}
 protected void Bind(RectangleF r,Action click,string label="",Cursor cursor=null){hits.Add(new Hit{r=r,click=click,label=label,cursor=cursor??Cursors.Hand});}
 protected bool Hot(RectangleF r){return r.Contains(mouse);}
 protected void Button(RectangleF r,string title,Action act,bool primary=false,string icon="",bool enabled=true,int baseColor=0x21353c){
  int fg=enabled?(primary?Black:White):0x78888b;
  Box(r,!enabled?0x253238:primary?(Hot(r)?0xffe2ab:Gold):(Hot(r)?Hover:baseColor),9);
  if(icon!=""){
   float x=r.X+(r.Width-16*title.Length-24)/2;
   IconText(icon,R(x,r.Y,22,r.Height),16,fg);Label(title,R(x+26,r.Y,r.Right-x-26,r.Height),14,fg,true);
  }else Label(title,r,14,fg,true,1);
  if(enabled)Bind(r,act);
 }
 protected void Link(RectangleF r,string title,Action act,int align=0,int color=Gold){
  Label(title,r,13,Hot(r)?White:color,false,align);Bind(r,act);
 }
 protected void Fit(Image b,RectangleF r){
  float s=Math.Min(r.Width/b.Width,r.Height/b.Height);
  g.InterpolationMode=InterpolationMode.HighQualityBicubic;
  g.DrawImage(b,R(r.X+(r.Width-b.Width*s)/2,r.Y+(r.Height-b.Height*s)/2,b.Width*s,b.Height*s));
 }
 protected void Toggle(RectangleF r,string title,bool state,Action set){
  Label(title,r,14,Hot(r)?White:0xcddddc);
  float x=r.Right-36,y=r.Y+r.Height/2;
  Box(R(x,y-10,36,20),state?Gold:0x3c5056,10);
  Dot(x+(state?26:10),y,7,state?Black:0xc7d6d5);Bind(r,set);
 }
 Hit Find(){return hits.FindLast(a=>a.r.Contains(mouse));}
 protected override void OnMouseMove(MouseEventArgs e){
  base.OnMouseMove(e);var old=Find();mouse=At(e);var h=Find();Cursor=h==null?Cursors.Default:h.cursor;
  string s=h==null?"":h.label;if(s!=lastTip){tip.SetToolTip(this,s);lastTip=s;}
  if(old!=h)Invalidate();
 }
 protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);mouse=new PointF(-1,-1);Invalidate();}
 protected bool ClickAt(MouseEventArgs e){
  mouse=At(e);focusHit=-1;
  if(e.Button!=MouseButtons.Left)return false;
  var h=Find();if(h==null)return false;
  h.click();Invalidate();return true;
 }
 protected override void OnMouseDown(MouseEventArgs e){base.OnMouseDown(e);ClickAt(e);}
 protected override bool ProcessCmdKey(ref Message m,Keys key){
  if(key==Keys.Escape&&FormBorderStyle==FormBorderStyle.FixedDialog){Close();return true;}
  if((key==Keys.Tab||key==(Keys.Shift|Keys.Tab))&&hits.Count>0){focusHit=(focusHit+((key==Keys.Tab)?1:hits.Count-1))%hits.Count;Invalidate();return true;}
  if((key==Keys.Enter||key==Keys.Space)&&focusHit>=0&&focusHit<hits.Count){hits[focusHit].click();Invalidate();return true;}
  return base.ProcessCmdKey(ref m,key);
 }
 protected override void Dispose(bool disposing){if(disposing){foreach(var f in fonts.Values)f.Dispose();tip.Dispose();}base.Dispose(disposing);}
 public void CaptureUI(string path){using(var b=new Bitmap(ClientSize.Width,ClientSize.Height))using(Graphics gc=Graphics.FromImage(b)){OnPaint(new PaintEventArgs(gc,ClientRectangle));b.Save(path,System.Drawing.Imaging.ImageFormat.Png);}}
}
class Detail:Surface{
 Bitmap b;
 public Detail(Bitmap art):base("挂件细节",630,660,true){b=art;}
 protected override void PaintUI(){
  Label("挂件细节",R(28,8,300,54),19,White,true);
  Box(R(26,66,W-52,H-150),0x20343a,16);Fit(b,R(47,88,W-94,H-194));
  Button(R(W/2-68,H-64,136,42),"返回",Close,true);
 }
}
}
