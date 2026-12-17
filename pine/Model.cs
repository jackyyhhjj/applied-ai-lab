using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace Pine {
[StructLayout(LayoutKind.Sequential,Pack=4)]
struct V {
 public float x,y,z;
 public V(double a,double b,double c){x=(float)a;y=(float)b;z=(float)c;}
 public static V operator+(V a,V b){return new V(a.x+b.x,a.y+b.y,a.z+b.z);}
 public static V operator-(V a,V b){return new V(a.x-b.x,a.y-b.y,a.z-b.z);}
 public static V operator*(V a,double b){return new V(a.x*b,a.y*b,a.z*b);}
 public static V Cross(V a,V b){return new V(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
 public static double Dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
 public V Unit(){return this*(1/Math.Max(.000001,Math.Sqrt(Dot(this,this))));}
 public static V R(double angle){return new V(Math.Sin(angle),0,Math.Cos(angle));}
 public static V Up=new V(0,1,0), X=new V(1,0,0), Z=new V(0,0,1);
}
[StructLayout(LayoutKind.Sequential,Pack=4)]
struct Vert {
 public V p; public uint color; public float u,v;
 public Vert(V a,uint c,double x,double y){p=a;color=c;u=(float)x;v=(float)y;}
}
class Mesh {
 public List<Vert> data=new List<Vert>();
 public Vert[] array;
 public void Finish(){array=data.ToArray();data=null;}
 public static uint C(int rgb,double k){
  return 0xff000000u | (uint)Math.Min(255,((rgb>>16)&255)*k) | ((uint)Math.Min(255,((rgb>>8)&255)*k)<<8) | ((uint)Math.Min(255,(rgb&255)*k)<<16);
 }
 public static int Mix(int a,int b,double f) {
  return ((int)(((a>>16)&255)*(1-f)+((b>>16)&255)*f)<<16)|((int)(((a>>8)&255)*(1-f)+((b>>8)&255)*f)<<8)|(int)((a&255)*(1-f)+(b&255)*f);
 }
 public void Tri(V a,V b,V c,uint ca,uint cb,uint cc){
  data.Add(new Vert(a,ca,0,0));data.Add(new Vert(b,cb,0,0));data.Add(new Vert(c,cc,0,0));
 }
 public void T(V a,V b,V c,int color,double k){uint q=C(color,k);Tri(a,b,c,q,q,q);}
 public void Quad(V a,V b,V c,V d,int color,double k){T(a,b,c,color,k);T(a,c,d,color,k);}
 public void Pic(V p,V dx,V dy,uint tint) {
  Vert a=new Vert(p-dx+dy,tint,0,0), b=new Vert(p-dx-dy,tint,0,1), c=new Vert(p+dx-dy,tint,1,1), d=new Vert(p+dx+dy,tint,1,0);
  data.Add(a);data.Add(b);data.Add(c);data.Add(c);data.Add(d);data.Add(a);
 }
 public void Rod(V a,V b,double r,double top,int color,int n){
  V v=(b-a).Unit(),u=V.Cross(v,Math.Abs(v.y)>.95?V.X:V.Up).Unit(),w=V.Cross(v,u);
  for(int i=0;i<n;i++){
   double h=i*Scene.Tau/n, j=(i+1)*Scene.Tau/n;
   V m=u*Math.Cos(h)+w*Math.Sin(h),l=u*Math.Cos(j)+w*Math.Sin(j);
   Quad(a+m*r,a+l*r,b+l*top,b+m*top,color,.84+.18*m.x+.13*m.z+.16*m.y);
   if(top>0)T(b,b+m*top,b+l*top,color,1.2);
  }
 }
 public void Ball(V p,double r,int color,int n) {
  V light=new V(-.36,.78,.52).Unit(),spec=new V(-.39,.55,.75).Unit();
  V[] ring=new V[n+1];uint[] shades=new uint[n+1];
  for(int j=0;j<=n/2;j++){
   double t=Math.PI*(2.0*j/n-.5);
   V prev=new V(),old=new V();uint c0=0,c1=0;
   for(int i=0;i<=n;i++) {
    V dir=V.R(i*Scene.Tau/n)*Math.Cos(t)+V.Up*Math.Sin(t), pos=p+dir*r;
    double d=V.Dot(dir,light),s=Math.Pow(Math.Max(0,V.Dot(dir,spec)),26);
    uint col=C(Mix(color,0xfff6d8,s*.96),.62+.54*Math.Max(0,d)+.21*Math.Pow(Math.Max(0,-dir.y),4)+s*.36);
    if(i>0&&j>0){Tri(old,ring[i],pos,c0,shades[i],col);Tri(old,pos,prev,c0,col,c1);}
    old=ring[i];c0=shades[i];prev=ring[i]=pos;c1=shades[i]=col;
   }
  }
 }
}
class Scene {
 public const double Tau=Math.PI*2;
 public Mesh solid=new Mesh(),art=new Mesh();
 public List<V> lights=new List<V>(),pins=new List<V>();
 public Bitmap decal;
 public int style,count,size;
 static V up=V.Up;
 Random rand=new Random(137);
 double Rnd(){return rand.NextDouble();}
 public static string[] Names={"冬青红金","霜雪银蓝","莓果粉金"};
 int Green,Tip,Red,Gold,Light;
 public static double Radius(int s,double y) {
  double t=Math.Max(.001,(5.02-y)/4.32);
  return .04+(s==1?1.42*Math.Pow(t,.86):s==2?1.72*Math.Pow(t,.68):1.67*Math.Pow(t,.88));
 }
 double Rad(double y){return Radius(style,y);}
 public Scene(int s,int amount,int scale,Bitmap pic) {
  decal=pic;style=s;count=amount;size=scale;
  Green=new[]{0x115340,0x396078,0x813c58}[s];Tip=new[]{0x439678,0xd2f5ff,0xffa8b1}[s];
  Red=new[]{0xd72036,0x438fdc,0xe73c69}[s];Gold=new[]{0xfdb944,0xc7eaff,0xffc075}[s];
  Light=s==1?0xe2ffff:0xffec9c;
  solid.Rod(up*.02,up*4.6,.205,.06,0x76402b,16);
  solid.Rod(up*.01,up*.42,.44,.51,0x9b3831,24);
  solid.Rod(up*.36,up*.425,.52,.52,Gold,24);
  for(int j=0;j<10;j++){
   double y=.68+j*.442,r=Rad(y),h=Math.Min(5.10-y,.92+.31*r);
   solid.Rod(up*(y-.035),up*(y+h),r*.88,.02,Mesh.Mix(Green,0x071d26,.33),36);
   int n=(int)(12+r*11);
   for(int i=0;i<n;i++) {
    double a=(i+.45*(j%2)+Rnd()*.38)*Tau/n, f=.90+Rnd()*.16;
    V d=V.R(a),w=V.R(a+Math.PI*.5);
    V start=up*(y+h*.84)+d*r*.14,end=d*(r*f)+up*(y+Rnd()*.14-.08);
    double span=r*Math.PI/n*1.65;
    int col=Mesh.Mix(Green,Tip,.02+Rnd()*.26);
    Bough(start,end,w*span,d,col,1);
    for(int k=0;k<7;k++){
     double t=.34+k*.086;
     V o=start+(end-start)*t+up*(.065*Math.Sin(t*Math.PI));
     for(int f2=-1;f2<=1;f2+=2) {
      V e=o+d*(.12*r+.028)+w*(span*(.55+Rnd()*.58)*f2*(1.17-.46*t))-up*(.08+.135*Rnd());
      Bough(o,e,w*span*.44,d,Mesh.Mix(col,Tip,Rnd()*.28),.8);
     }
    }
   }
  }
  Star();
  int layers=amount<=16?4:amount<=30?5:6;
  int left=amount;double gap=3.49/(layers-1);
  for(int j=0;j<layers;j++){
   double y=.99+gap*j;
   int n=j==layers-1?left:Math.Max(1,(int)Math.Round(amount*(layers-j+1.0)/(layers*(layers+3)*.5)));
   left-=n;
   for(int i=0;i<n;i++){
    double a=(i+(j%2==0?0:.48))*Tau/n+j*.09;
    V p=V.R(a)*(Rad(y)+.18)+up*(y+.045*Math.Sin(a*3+j));
    double side=.57*(scale/100.0)*(1-.19*j/layers);
    double ratio=(double)pic.Width/pic.Height,sx=side*.5*Math.Min(1,ratio),sy=side*.5*Math.Min(1,1/ratio);
    V hook=p+up*sy;
    solid.Rod(hook-up*.04,hook+up*.115-V.R(a)*.21,.009,.009,Gold,5);
    solid.Ball(hook,.026,Gold,8);
    art.Pic(p,V.R(a+Math.PI*.5)*sx,up*sy,0xffffffff);
    pins.Add(p);
   }
  }
  for(int j=0;j<6;j++){
   double y=.9+j*.68;
   int n=(int)(Rad(y)*7+4);
   for(int i=0;i<n;i++){
    double a=(i+.37+j*.42)*Tau/n, by=y+Rnd()*.26;
    V p=V.R(a)*(Rad(by)+.105)+up*by;
    double r=.065+Rnd()*.066;
    if(pins.Exists(delegate(V q){return V.Dot(q-p,q-p)<.115;}))continue;
    solid.Ball(p,r,(i+j)%3==0?Gold:(i+j)%3==1?Red:0xffe4ad,12);
    solid.Rod(p+up*r*.95,p+up*(r+.038),r*.29,r*.29,Gold,6);
   }
  }
  V last=new V();
  for(int i=0;i<=480;i++){
   double a=i*Tau/96+.3,y=.69+i*.00862+.078*Math.Cos(4*a);
   V p=V.R(a)*(Rad(y)+.118)+up*y;
   if(i>0)solid.Rod(last,p,.011,.011,Gold,4);
   if(i%4==0){solid.Ball(p,.035,Light,6); lights.Add(p);}
   last=p;
  }
  for(int i=0;i<95;i++){
   double a=Rnd()*Tau,y=.84+Rnd()*3.92;
   V p=V.R(a)*(Rad(y)+.105)+up*y;
   solid.Ball(p,.024,Light,6);lights.Add(p);
  }
  for(int i=0;i<8;i++) {
   double a=Tau*(i+.6)/8;
   Box(V.R(a)*(.9+.28*Rnd()),a+.3,.41+Rnd()*.27,.28+.28*Rnd(),i%3==0?0xffdbab:i%3==1?Red:Green,i%3==0?Red:Gold);
  }
  solid.Finish();art.Finish();
 }
 void Bough(V a,V b,V w,V d,int col,double k){
  V m=a+(b-a)*.62, l=m-w,r=m+w,top=m+d*(.48*Math.Sqrt(V.Dot(w,w)))+up*.042;
  uint shade=Mesh.C(col,k*.48),mid=Mesh.C(col,k*.87),bright=Mesh.C(col,k*1.24);
  uint tip=Mesh.C(Mesh.Mix(col,Tip,(style==1?.78:.43)*Rnd()+.15),k*1.3);
  solid.Tri(a,l,top,shade,mid,bright);solid.Tri(a,top,r,shade,bright,mid);
  solid.Tri(top,l,b,bright,mid,tip);solid.Tri(top,b,r,bright,tip,mid);
  solid.Tri(a,b,l,shade,mid,shade);solid.Tri(a,r,b,shade,shade,mid);
 }
 void Star(){
  V p=up*5.285;solid.Rod(up*4.84,p,.035,.025,Gold,8);
  for(int side=-1;side<=1;side+=2)for(int i=0;i<10;i++){
   double a=i*Tau/10,b=(i+1)*Tau/10;
   V l=new V(Math.Sin(a),Math.Cos(a),0)*(i%2==0?.425:.2);
   V r=new V(Math.Sin(b),Math.Cos(b),0)*(i%2==1?.425:.2);
   solid.T(p+V.Z*(side*.145),p+l,p+r,(i+side+1)%2==0?0xffe18a:0xffb42c,1+(l.y+r.y)*.22);
  }
 }
 void Box(V p,double angle,double w,double h,int body,int ribbon){
  V x=V.R(angle+Math.PI*.5),z=V.R(angle),o=p+up*h;
  for(int i=0;i<4;i++){
   V n=V.R(angle+i*Math.PI*.5),d=V.R(angle+(i+1)*Math.PI*.5),m=p+n*w*.5;
   double k=.76+.17*n.z-.15*n.x;
   solid.Quad(m-d*w*.5,m+d*w*.5,m+d*w*.5+up*h,m-d*w*.5+up*h,body,k);
   m=m+n*.003;
   solid.Quad(m-d*w*.09,m+d*w*.09,m+d*w*.09+up*h,m-d*w*.09+up*h,ribbon,k);
   m=m+n*.006+up*h*.8;
   solid.Quad(m-d*w*.52,m+d*w*.52,m+d*w*.52+up*h*.2,m-d*w*.52+up*h*.2,body,k*1.18);
  }
  x=x*w*.52;z=z*w*.52;solid.Quad(o-x-z,o+x-z,o+x+z,o-x+z,body,1.05);
  o=o+up*.004;
  solid.Quad(o-x-z*.18,o+x-z*.18,o+x+z*.18,o-x+z*.18,ribbon,1.05);
  solid.Quad(o-z-x*.18,o+z-x*.18,o+z+x*.18,o-z+x*.18,ribbon,1.05);
  for(int s=-1;s<=1;s+=2){
   V prev=o;
   for(int i=1;i<=12;i++){
    double a=Tau*i/12;V next=o+x*(s*.32*(1-Math.Cos(a)))+up*w*(.11*(1-Math.Cos(a))+.09*Math.Sin(a));
    solid.Quad(prev-z*.14,prev+z*.14,next+z*.14,next-z*.14,ribbon,.9+.22*Math.Sin(a));prev=next;
   }
  }
 }
}
}
