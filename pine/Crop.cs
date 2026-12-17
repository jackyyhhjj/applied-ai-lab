using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Collections.Generic;
using System.Windows.Forms;
namespace Pine{
class CropDialog:Surface{
 readonly Bitmap photo;
 public Bitmap result;
 Bitmap preview;
 GraphicsPath selection;
 List<PointF> points=new List<PointF>();
 int mode;bool drawing,moving;
 float zoom=1,offsetX,offsetY;
 PointF last;
 public CropDialog(Bitmap src):base("圈选照片挂件",1000,680,true){photo=src;}
 RectangleF Board{get{return R(22,82,W-282,H-154);}}
 float ScalePhoto{get{return Math.Min(Board.Width/photo.Width,Board.Height/photo.Height)*zoom;}}
 RectangleF PhotoBounds{get{
  var a=Board;float w=ScalePhoto*photo.Width,h=ScalePhoto*photo.Height;
  return R(a.X+(a.Width-w)/2+offsetX,a.Y+(a.Height-h)/2+offsetY,w,h);
 }}
 PointF Local(PointF p){
  var b=PhotoBounds;
  return new PointF(Math.Max(0,Math.Min(photo.Width,(p.X-b.X)/ScalePhoto)),Math.Max(0,Math.Min(photo.Height,(p.Y-b.Y)/ScalePhoto)));
 }
 void ClearCut(){
  if(preview!=null){preview.Dispose();preview=null;}
  if(selection!=null){selection.Dispose();selection=null;}points.Clear();
 }
 void SetMode(int i){mode=i;}
 void Reset(){offsetX=offsetY=0;zoom=1;}
 void Clamp(){
  float x=Math.Max(0,(PhotoBounds.Width-Board.Width)/2),y=Math.Max(0,(PhotoBounds.Height-Board.Height)/2);
  offsetX=Math.Max(-x,Math.Min(x,offsetX));offsetY=Math.Max(-y,Math.Min(y,offsetY));
 }
 void ZoomAt(float factor,PointF p){
  float z=Math.Min(16,Math.Max(1,zoom*factor)),k=z/zoom;
  offsetX=(p.X-Board.X-Board.Width/2)*(1-k)+offsetX*k;
  offsetY=(p.Y-Board.Y-Board.Height/2)*(1-k)+offsetY*k;
  zoom=z;Clamp();Invalidate();
 }
 void Full(){ClearCut();selection=new GraphicsPath();selection.AddRectangle(new Rectangle(0,0,photo.Width,photo.Height));preview=Art.Cut(photo,selection);}
 void Confirm(){if(preview==null)return;result=preview;preview=null;DialogResult=DialogResult.OK;Close();}
 GraphicsPath Shape(){
  if(points.Count<2)return null;
  var p=new GraphicsPath();
  if(mode==1){
   PointF a=points[0],b=points[points.Count-1];float w=Math.Abs(a.X-b.X),h=Math.Abs(a.Y-b.Y);
   if(w<.01||h<.01){p.Dispose();return null;}
   p.AddEllipse(Math.Min(a.X,b.X),Math.Min(a.Y,b.Y),w,h);
  }else{
   var a=points.ToArray();p.AddLines(a);if(a.Length>=3)p.CloseFigure();
  }
  return p;
 }
 protected override void PaintUI(){
  Label("圈选挂件",R(22,14,151,48),22,White,true);
  string[] names={"自由圈选","椭圆","移动图片"};
  for(int i=0;i<3;i++){int n=i;Button(R(182+i*114,20,106,38),names[i],()=>SetMode(n),mode==i);}
  Link(R(550,21,72,36),"使用整图",Full,1);
  Link(R(630,21,75,36),"清除选区",ClearCut,1,Muted);
  var board=Board;Box(board,0x091417,10);
  var st=g.Save();g.SetClip(board);var img=PhotoBounds;
  g.InterpolationMode=InterpolationMode.HighQualityBilinear;g.DrawImage(photo,img);
  if(drawing||selection!=null){
   using(var p=drawing?Shape():(GraphicsPath)selection.Clone()){
    if(p!=null){
     using(var mat=new Matrix(ScalePhoto,0,0,ScalePhoto,img.X,img.Y))p.Transform(mat);
     if(!drawing){
      using(var outside=new Region(img))using(var shade=new SolidBrush(Color.FromArgb(145,0,6,10))){
       outside.Exclude(p);g.FillRegion(shade,outside);
      }
     }
     using(var pen=new Pen(Color.FromArgb(160,8,18,21),4))g.DrawPath(pen,p);
     using(var pen=new Pen(Art.Hex(Gold),2))g.DrawPath(pen,p);
    }
   }
  }
  g.Restore(st);
  float x=W-235;
  Label("挂件预览",R(x,16,206,46),16,White,true);
  Box(R(x,82,210,210),0x22343b,12);
  if(preview!=null)Fit(preview,R(x+10,92,190,190));
  else {IconText("\uE91B",R(x,140,210,48),30,Muted);Label("选好后在这里预览",R(x,192,210,39),14,Muted,false,1);}
  Label(mode==1?"拖出椭圆，松开完成选择":mode==2?"拖动图片，切回圈选工具":"沿着想保留的轮廓画一圈",R(x,317,215,30),14,White,true);
  Label("松开鼠标后自动闭合。",R(x,356,218,24),13,Muted);
  Label("只保留圈内像素，重新画",R(x,381,218,24),13,Muted);
  Label("一圈即可替换选区。",R(x,406,218,24),13,Muted);
  if(!drawing&&selection!=null&&preview==null)Label("选区没有可见内容，请重画。",R(x,457,223,36),13,Gold);
  Button(R(x,H-122,210,48),"挂到树上",Confirm,true,"",preview!=null);
  Button(R(x,H-62,210,41),"取消",Close);
  Label("滚轮缩放  ·  右键拖动平移",R(23,H-61,316,44),14,Muted);
  Link(R(board.Right-218,H-60,95,40),"适应窗口",Reset,1);
  Label((int)Math.Round(zoom*100)+"%",R(board.Right-98,H-60,98,40),14,White,false,1);
 }
 protected override void OnMouseDown(MouseEventArgs e){
  PointF p=At(e);if(!Board.Contains(p)){base.OnMouseDown(e);return;}
  if(mode==2||e.Button==MouseButtons.Right||e.Button==MouseButtons.Middle){
   moving=true;last=p;Capture=true;return;
  }
  if(e.Button==MouseButtons.Left&&PhotoBounds.Contains(p)){
   ClearCut();drawing=true;Capture=true;points.Add(Local(p));Invalidate();
  }
 }
 protected override void OnMouseMove(MouseEventArgs e){
  base.OnMouseMove(e);PointF p=At(e);
  if(moving){offsetX+=p.X-last.X;offsetY+=p.Y-last.Y;last=p;Clamp();Invalidate();}
  if(drawing){points.Add(Local(p));Invalidate();}
  if(Board.Contains(p))Cursor=mode==2||moving?Cursors.SizeAll:Cursors.Cross;
 }
 protected override void OnMouseUp(MouseEventArgs e){
  base.OnMouseUp(e);
  if(drawing){
   points.Add(Local(At(e)));selection=Shape();
   if(selection!=null&&selection.PointCount>=3)preview=Art.Cut(photo,selection);
  }
  moving=drawing=false;Capture=false;Invalidate();
 }
 protected override void OnMouseWheel(MouseEventArgs e){if(!drawing&&Board.Contains(At(e)))ZoomAt(e.Delta>0?1.24f:1/1.24f,At(e));}
 protected override void Dispose(bool disposing){if(disposing)ClearCut();base.Dispose(disposing);}
}
}
