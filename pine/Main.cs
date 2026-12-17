using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;
namespace Pine {
class Studio:Surface {
 Renderer render;
 Bitmap decal,photo,frame;
 Bitmap[] thumbs=new Bitmap[3];
 View view=new View();
 Scene scene;
 Timer timer=new Timer{Interval=25};
 Stopwatch watch=Stopwatch.StartNew();
 Bell bell=new Bell();
 bool isModel;
 bool sound=true,spin=false,dirty=true,drag,pan,shifted;
 int style,count=24,size=105,slider;
 double velocity,previous;
 PointF last,origin;
 long lastMove;
 RectangleF Stage{get{return R(0,70,W-343,H-70);}}
 float Side{get{return W-318;}}
 public Studio():base("松间礼物  ·  圣诞树工坊",1160,782,false){
  render=new Renderer();decal=Art.Ginger();AllowDrop=true;
  for(int i=0;i<3;i++){
   var s=new Scene(i,count,size,decal);
   using(var b=render.Render(s,new View{snow=false},348,362))thumbs[i]=Export.Reduce(b,174,181);
   if(i==0)scene=s;
  }
  timer.Tick+=delegate{
   double now=watch.Elapsed.TotalSeconds,dt=Math.Min(.08,now-previous);previous=now;
   if(!Visible||WindowState==FormWindowState.Minimized||!Enabled)return;
   view.phase=(view.phase+dt/8)%1;
   if(spin)view.angle+=dt*19;
   if(!drag&&Math.Abs(velocity)>1){view.angle+=velocity*dt;velocity*=Math.Exp(-5*dt);}
   if(view.snow||view.lights||spin||Math.Abs(velocity)>1)RefreshScene();
  };
  timer.Start();
  DragEnter+=delegate(object o,DragEventArgs e){if(e.Data.GetDataPresent(DataFormats.FileDrop)||e.Data.GetDataPresent(DataFormats.Bitmap))e.Effect=DragDropEffects.Copy;};
  DragDrop+=delegate(object o,DragEventArgs e){Receive(e.Data);};
 }
 void RefreshScene(){dirty=true;Invalidate();}
 void Rebuild(bool chime=true){
  scene=new Scene(style,count,size,decal);RefreshScene();if(sound&&chime)bell.Play();
 }
 void Reset(){view.Reset();velocity=0;spin=false;RefreshScene();}
 void Rotate(){spin=!spin;velocity=0;RefreshScene();}
 void SelectStyle(int i){if(i!=style){style=i;Rebuild();}}
 void Demo(){
  if(photo!=null)photo.Dispose();photo=null;decal.Dispose();isModel=false;decal=Art.Ginger();Rebuild();
 }
 void Info(string s){MessageBox.Show(this,s,"松间礼物",MessageBoxButtons.OK,MessageBoxIcon.Information);}
 void Open(){
  using(var d=new OpenFileDialog{Title="选择图片或本应用导出的模型",Filter="图片或松间礼物模型|*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.tif;*.tiff;*.jfif;*.webp;*.heic;*.avif;*.glb|松间礼物模型|*.glb|所有文件|*.*"}){
   if(d.ShowDialog(this)==DialogResult.OK)LoadPhoto(d.FileName);
  }
 }
 public void LoadPhoto(string path){
  if(string.Equals(Path.GetExtension(path),".glb",StringComparison.OrdinalIgnoreCase)){
   try{
    Scene next=Export.OpenTree(path);
    if(photo!=null)photo.Dispose();photo=null;
    decal.Dispose();isModel=true;decal=next.decal;scene=next;style=next.style;count=next.count;size=next.size;Reset();if(sound)bell.Play();
   }catch{Info("只能重新打开由松间礼物导出的完整 GLB 文件。");}
   return;
  }
  try{Edit(Art.Load(path));}catch(Exception){Info("这张图片无法读取。请尝试将它另存为 JPG 或 PNG 后再导入。");}
 }
 void Paste(){
  try{Receive(Clipboard.GetDataObject());}catch{Info("暂时无法读取剪贴板，请重新复制图片。");}
 }
 void Receive(IDataObject data){
  try{
   if(data!=null&&data.GetDataPresent(DataFormats.FileDrop)){
    var files=data.GetData(DataFormats.FileDrop) as string[];
    if(files!=null&&files.Length>0){LoadPhoto(files[0]);return;}
   }
   if(data!=null&&data.GetDataPresent("PNG")){
    var stream=data.GetData("PNG") as Stream;
    if(stream!=null){stream.Position=0;using(var im=Image.FromStream(stream))Edit(Art.Limit(im));return;}
   }
   if(data!=null&&data.GetDataPresent(DataFormats.Bitmap)){
    using(var im=data.GetData(DataFormats.Bitmap) as Image){if(im!=null){Edit(Art.Limit(im));return;}}
   }
   Info("请先复制一张图片或图片文件。");
  }catch{Info("图片读取失败，请尝试从文件导入。");}
 }
 void Edit(Bitmap source){
  try{
   using(var window=new CropDialog(source)){
    if(window.ShowDialog(this)!=DialogResult.OK)return;
    if(photo!=null&&source!=photo)photo.Dispose();photo=source;
    decal.Dispose();isModel=false;decal=window.result;Reset();Rebuild();
   }
  }finally{if(source!=photo)source.Dispose();}
 }
 void Inspect(){using(var dlg=new Detail(decal))dlg.ShowDialog(this);}
 void Share(){
  using(var dlg=new ShareDialog(scene,view.Copy(),Stage.Width/Stage.Height))dlg.ShowDialog(this);
  RefreshScene();
 }
 void Sound(){sound=!sound;if(sound)bell.Play();}
 void Zoom(double factor,PointF p){
  var s=Stage;double z=Math.Min(5,Math.Max(.62,view.zoom*factor)),q=view.Scale((int)s.Width,(int)s.Height);
  double x=(p.X-s.Width/2)/q,y=(s.Y+s.Height*.5-p.Y)/q;
  view.px+=x*(view.zoom/z-1);view.py+=y*(view.zoom/z-1);view.zoom=z;Clamp();RefreshScene();
 }
 void Clamp(){
  double r=Math.Max(0,1-1/view.zoom);view.px=Math.Max(-2.2*r,Math.Min(2.2*r,view.px));view.py=Math.Max(-3.25*r,Math.Min(3.25*r,view.py));
 }
 void ZoomCenter(double by){Zoom(by,new PointF(Stage.Width/2,Stage.Y+Stage.Height/2));}
 void PaintStage(){
  var s=Stage;float scale=Math.Min(1.48f*F,2048f/Math.Max(s.Width,s.Height));
  int w=(int)(s.Width*scale),h=(int)(s.Height*scale);
  if(dirty||frame==null||frame.Width!=w||frame.Height!=h){
   if(frame!=null)frame.Dispose();frame=render.Render(scene,view,w,h);dirty=false;
  }
  g.InterpolationMode=InterpolationMode.HighQualityBilinear;g.DrawImage(frame,s);
  float mid=s.Width/2,y=H-66;
  Box(R(mid-159,y,318,48),0x0a161d,24,0x39515a,237);
  var turn=R(mid-150,y+4,108,40);
  IconText(spin?"\uE769":"\uE768",R(turn.X+6,turn.Y,26,40),15,spin||Hot(turn)?Gold:White);
  Label(spin?"暂停旋转":"自动旋转",R(turn.X+35,turn.Y,73,40),14,spin||Hot(turn)?Gold:White);
  Bind(turn,Rotate,"空格键开始或暂停旋转");
  Stroke(mid-33,y+13,mid-33,y+35,0x405054);
  Tool(R(mid-26,y+4,37,40),"\uE738",()=>ZoomCenter(1/1.23),"缩小");
  Label(Math.Round(view.zoom*100)+"%",R(mid+10,y+3,54,42),14,White,true,1,"Segoe UI");
  Tool(R(mid+64,y+4,37,40),"\uE710",()=>ZoomCenter(1.23),"放大");
  Stroke(mid+105,y+13,mid+105,y+35,0x405054);
  Tool(R(mid+110,y+4,41,40),"\uE72C",Reset,"复位视角");
 }
 void Tool(RectangleF r,string icon,Action act,string tip){
  if(Hot(r))Box(r,Hover,16);
  IconText(icon,r,16,Hot(r)?Gold:White);Bind(r,act,tip);
 }
 void Range(float y,string title,int id,int value,int lo,int hi,string suffix){
  float x=Side;Label(title,R(x,y,130,26),14);
  Label(value+suffix,R(x+180,y,112,26),14,Gold,true,2);
  float ratio=(float)(value-lo)/(hi-lo),a=x+6,b=a+280*ratio;
  Box(R(a,y+40,280,4),0x374c51,2);if(b>a+4)Box(R(a,y+40,b-a,4),Gold,2);
  Dot(b,y+42,8,Gold);
  Bind(R(x,y+29,292,27),()=>{slider=id;Capture=true;SetSlider(mouse.X);},"拖动调节",Cursors.SizeWE);
 }
 void SetSlider(float x){
  double t=Math.Max(0,Math.Min(1,(x-Side-6)/280));int n=count,k=size;
  if(slider==1)count=8+(int)Math.Round(t*40);else size=55+(int)Math.Round(t*110);
  if(n!=count||k!=size)Rebuild(false);
 }
 protected override void PaintUI(){
  PaintStage();
  Box(R(0,0,W,70),Bg);
  using(var brush=new SolidBrush(Art.Hex(Gold))){
   float cx=39;
   for(int i=0;i<3;i++){
    int dy=19+7*i,dx=8+3*i;
    g.FillPolygon(brush,new PointF[]{new PointF(cx,dy),new PointF(cx-dx,dy+15),new PointF(cx+dx,dy+15)});
   }
   Dot(cx,16,2,Gold);Stroke(cx,47,cx,52,Gold,3);
  }
  Label("松间礼物",R(67,0,116,70),21,White,true);
  Stroke(181,25,181,46,Line);
  Label("圣诞树工坊",R(201,0,150,70),14,Muted);
  var audio=R(W-275,15,98,40);
  IconText(sound?"\uE995":"\uE74F",R(audio.X,audio.Y,30,40),18,sound?Gold:Muted);
  Label(sound?"音效开":"音效关",R(audio.X+33,audio.Y,65,40),14,Hot(audio)?Gold:White);Bind(audio,Sound,"切换操作音效");
  Button(R(W-165,14,141,42),"导出与分享",Share,true,"\uE72D");
  Box(R(W-343,70,343,H-70),Panel);
  Stroke(0,70,W,70);Stroke(W-343,70,W-343,H);
  float x=Side;
  Label("照片挂件",R(x,92,151,30),17,White,true);
  if(photo!=null||isModel)Link(R(x+175,92,117,30),"恢复示例",Demo,2,Muted);
  var r=R(x,138,93,89);
  Box(r,Hot(r)?Hover:0x20353a,12,Line);
  Fit(decal,R(x+9,144,75,76));Bind(r,Inspect,"查看挂件细节");
  IconText("\uE721",R(r.Right-23,r.Bottom-23,21,21),13);
  Button(R(x+108,138,184,43),photo==null&&!isModel?"导入图片":"更换图片",Open,false,"\uE8B9",true,0x285648);
  if(photo==null)Link(R(x+108,187,184,38),"粘贴图片   Ctrl + V",Paste,1);
  else Link(R(x+108,187,184,38),"重新圈选",()=>Edit(photo),1);
  Label(isModel?"已打开模型，可更换挂件或调整样式":"可拖入图片，或重新打开本应用的 GLB",R(x,232,302,33),13,Muted);
  Stroke(x,276,x+292,276);
  Label("圣诞树样式",R(x,291,230,35),17,White,true);
  for(int i=0;i<3;i++){
   int n=i;float left=x+100*i;var tile=R(left,342,92,123);
   GraphicsState st=g.Save();using(var path=Art.Round(tile,10))g.SetClip(path);
   g.DrawImage(thumbs[i],R(left,342,92,96));
   Box(R(left,436,92,31),style==n?0x433b2c:0x1b3038);
   g.Restore(st);
   Box(tile,-1,10,style==i?Gold:Hot(tile)?Muted:Line);
   Label(Scene.Names[i],R(left,435,92,30),13,style==i?Gold:White,false,1);
   if(style==i){Dot(left+78,356,8,Gold);IconText("\uE73E",R(left+70,348,16,16),10,Black);}
   Bind(tile,()=>SelectStyle(n));
  }
  Range(486,"挂件数量",1,count,8,48," 个");Range(550,"挂件大小",2,size,55,165,"%");
  Stroke(x,621,x+292,621);
  Toggle(R(x,634,127,47),"飘雪",view.snow,()=>{view.snow=!view.snow;RefreshScene();});
  Toggle(R(x+166,634,126,47),"灯光",view.lights,()=>{view.lights=!view.lights;RefreshScene();});
  Stroke(x,696,x+292,696);
  IconText("\uE962",R(x,708,22,30),15,Muted);
  Label("左右拖动旋转，滚轮缩放",R(x+29,708,270,30),13,Muted);
  Label("放大后右键平移，点挂件看细节",R(x+29,733,270,26),13,Muted);
 }
 protected override void OnMouseDown(MouseEventArgs e){
  if(ClickAt(e))return;
  var p=At(e);if(!Stage.Contains(p))return;
  spin=false;velocity=0;shifted=false;drag=true;pan=e.Button!=MouseButtons.Left||(ModifierKeys&Keys.Shift)!=0;last=origin=p;Capture=true;Invalidate();
 }
 protected override void OnMouseMove(MouseEventArgs e){
  base.OnMouseMove(e);var p=At(e);
  if(slider>0){SetSlider(p.X);return;}
  if(drag){
   float dx=p.X-last.X,dy=p.Y-last.Y;
   if(Math.Abs(p.X-origin.X)+Math.Abs(p.Y-origin.Y)>4)shifted=true;
   double scale=view.Scale((int)Stage.Width,(int)Stage.Height);
   if(pan){view.px+=dx/scale;view.py-=dy/scale;}
   else{view.angle+=dx*.46;velocity=Math.Max(-240,Math.Min(240,dx*11));lastMove=watch.ElapsedMilliseconds;if(view.zoom>1)view.py-=dy/scale;}
   Clamp();last=p;RefreshScene();
  }
  if(Stage.Contains(p)&&Cursor==Cursors.Default)Cursor=Cursors.SizeWE;
 }
 protected override void OnMouseUp(MouseEventArgs e){
  if(watch.ElapsedMilliseconds-lastMove>100)velocity=0;
  bool inspect=drag&&!shifted&&!pan;
  drag=false;Capture=false;slider=0;
  if(inspect){
   velocity=0;var s=Stage;double scale=view.Scale((int)s.Width,(int)s.Height),a=view.angle*Math.PI/180;
   foreach(var v in scene.pins){
    double z=v.z*Math.Cos(a)-v.x*Math.Sin(a);if(z<0)continue;
    double x=(v.x*Math.Cos(a)+v.z*Math.Sin(a)+view.px)*scale+s.Width/2;
    double y=s.Y+s.Height/2-(v.y*.99027-z*.13917+view.py-2.52)*scale;
    if(Math.Max(Math.Abs(origin.X-x),Math.Abs(origin.Y-y))<.003*size*scale){Inspect();break;}
   }
  }
  base.OnMouseUp(e);
 }
 [StructLayout(LayoutKind.Sequential)]
 struct Gesture{
  public uint length,flags,id;public IntPtr target;public short x,y;public uint instance,sequence;public ulong arg;public uint extra;
 }
 [DllImport("user32.dll")]static extern bool GetGestureInfo(IntPtr handle,ref Gesture info);
 [DllImport("user32.dll")]static extern bool CloseGestureInfoHandle(IntPtr handle);
 double pinch;
 protected override void WndProc(ref Message m){
  if(m.Msg==0x119&&F>0){
   var gi=new Gesture();gi.length=(uint)Marshal.SizeOf(gi);
   if(GetGestureInfo(m.LParam,ref gi)&&gi.id==3){
    var client=PointToClient(new Point(gi.x,gi.y));var p=new PointF(client.X/F,client.Y/F);
    double current=(double)(gi.arg&0xffffffffUL);
    if(Stage.Contains(p)&&pinch>0&&current>0&&(gi.flags&1)==0)Zoom(current/pinch,p);
    pinch=(gi.flags&4)!=0?0:current;CloseGestureInfoHandle(m.LParam);m.Result=IntPtr.Zero;return;
   }
  }
  base.WndProc(ref m);
 }
 protected override void OnMouseWheel(MouseEventArgs e){if(Stage.Contains(At(e)))Zoom(Math.Pow(1.17,e.Delta/120.0),At(e));}
 protected override bool ProcessCmdKey(ref Message m,Keys key){
  if(key==(Keys.Control|Keys.O)){Open();return true;}
  if(key==(Keys.Control|Keys.V)){Paste();return true;}
  if(key==(Keys.Control|Keys.S)){Share();return true;}
  if(key==Keys.Home){Reset();return true;}
  if(key==Keys.Left||key==Keys.Right){spin=false;view.angle+=key==Keys.Left?-10:10;RefreshScene();return true;}
  if(key==Keys.Add||key==Keys.Oemplus){ZoomCenter(1.23);return true;}
  if(key==Keys.Subtract||key==Keys.OemMinus){ZoomCenter(1/1.23);return true;}
  if(base.ProcessCmdKey(ref m,key))return true;
  if(key==Keys.Space){Rotate();return true;}
  return false;
 }
 protected override void Dispose(bool disposing){
  if(disposing){timer.Dispose();bell.Dispose();render.Dispose();decal.Dispose();if(photo!=null)photo.Dispose();if(frame!=null)frame.Dispose();foreach(var b in thumbs)b.Dispose();}
  base.Dispose(disposing);
 }
}
static class Program{
 [DllImport("user32.dll")]static extern bool SetProcessDPIAware();
 [STAThread]static void Main(string[] args){
  SetProcessDPIAware();Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
  try{
   var app=new Studio();
   if(args.Length>0&&File.Exists(args[0]))app.Shown+=delegate{app.BeginInvoke((Action)(()=>app.LoadPhoto(args[0])));};
   Application.Run(app);
  }catch(Exception ex){MessageBox.Show(ex.Message,"松间礼物",MessageBoxButtons.OK,MessageBoxIcon.Error);}
 }
}
}
