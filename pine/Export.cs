using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Linq;
using System.Collections;
using System.Web.Script.Serialization;
namespace Pine {
static class Export {
 public static Bitmap Reduce(Bitmap b,int w,int h) {
  Bitmap small=new Bitmap(w,h,PixelFormat.Format32bppRgb);
  using(Graphics g=Graphics.FromImage(small)){g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.PixelOffsetMode=PixelOffsetMode.Half;g.DrawImage(b,new Rectangle(0,0,w,h));}
  return small;
 }
 public static Bitmap Still(Renderer r,Scene s,View v,double ratio){
  int w=(int)Math.Round(1920*Math.Min(ratio,1)),h=(int)Math.Round(1920*Math.Min(1/ratio,1));
  return r.Render(s,v,w,h);
 }
 public static void Save(string path,int mode,Scene s,View v,double aspect,Action<int> progress,bool lite=false){
  using(var ms=new MemoryStream()){
   if(mode==2)Glb(ms,s);
   else using(var render=new Renderer()){
    if(mode==0){using(var b=Still(render,s,v,aspect))b.Save(ms,ImageFormat.Png);}
    else {
     var cam=v.Copy();cam.Reset();
     using(var bw=new BinaryWriter(ms,Encoding.UTF8,true)){
      int side=lite?320:512,frames=lite?64:100;
      Gif gif=new Gif(bw,side,lite?12:8);
      for(int k=0;k<frames;k++){
       cam.angle=v.angle+360.0*k/frames;cam.phase=v.phase+k/(double)frames;
       using(Bitmap frame=render.Render(s,cam,side*2,side*2))using(Bitmap small=Reduce(frame,side,side))gif.Add(small);
       progress((k+1)*100/frames);
      }bw.Write((byte)59);
     }
    }
   }
   using(var output=new FileStream(path,FileMode.Create,FileAccess.Write)){ms.WriteTo(output);}
  }
 }
 static byte[] gamma=Enumerable.Range(0,256).Select(i=>(byte)Math.Round(255*(i<=10?i/3294.6:Math.Pow((i/255.0+.055)/1.055,2.4)))).ToArray();
 static uint Linear(uint c){return 0xff000000u|gamma[c&255]|((uint)gamma[(c>>8)&255]<<8)|((uint)gamma[(c>>16)&255]<<16);}
 static void Pad(BinaryWriter w){while((w.BaseStream.Position&3)!=0)w.Write((byte)0);}
 public static Scene OpenTree(string file){
  using(var stream=File.OpenRead(file))using(var r=new BinaryReader(stream)){
   if(stream.Length>24000000||r.ReadInt32()!=0x46546c67||r.ReadInt32()!=2||r.ReadInt32()!=stream.Length)throw new InvalidDataException();
   int length=r.ReadInt32();
   if(length<1||length>64000||r.ReadInt32()!=0x4e4f534a)throw new InvalidDataException();
   var parser=new JavaScriptSerializer{RecursionLimit=20,MaxJsonLength=64000};
   var root=parser.DeserializeObject(Encoding.UTF8.GetString(r.ReadBytes(length))) as Dictionary<string,object>;
   var asset=(Dictionary<string,object>)root["asset"];
   var meta=(Dictionary<string,object>)asset["extras"];
   if((string)asset["generator"]!="Pine Studio"||(int)meta["pineVersion"]!=1)throw new InvalidDataException();
   int style=(int)meta["style"],count=(int)meta["count"],size=(int)meta["size"];
   if(style<0||style>2||count<8||count>48||size<55||size>165)throw new InvalidDataException();
   var data=(Dictionary<string,object>)((object[])root["bufferViews"])[2];
   int start=(int)data["byteOffset"],n=(int)data["byteLength"],bin=r.ReadInt32();
   if(bin<0||r.ReadInt32()!=0x004e4942||start<0||n<24||n>6000000||bin!=stream.Length-stream.Position||n>bin-start)throw new InvalidDataException();
   stream.Position+=start;byte[] bytes=r.ReadBytes(n);
   if(BitConverter.ToUInt32(bytes,0)!=0x474e5089u||bytes[16]!=0||bytes[17]!=0||bytes[18]>4||bytes[20]!=0||bytes[21]!=0||bytes[22]>4)throw new InvalidDataException();
   using(var m=new MemoryStream(bytes))using(var b=Image.FromStream(m,false,true))return new Scene(style,count,size,new Bitmap(b));
  }
 }
 static void Glb(Stream dest,Scene s) {
  var views=new List<object>();var attrs=new List<object>();var parts=new List<object>();
  byte[] buffer;
  using(var bin=new MemoryStream())using(var w=new BinaryWriter(bin)){
   for(int i=0;i<2;i++){
    var verts=i==0?s.solid.array:s.art.array;int offset=(int)bin.Position;
    float[] min={100,100,100},max={-100,-100,-100};
    foreach(Vert v in verts){
     w.Write(v.p.x);w.Write(v.p.y);w.Write(v.p.z);
     min[0]=Math.Min(min[0],v.p.x);min[1]=Math.Min(min[1],v.p.y);min[2]=Math.Min(min[2],v.p.z);
     max[0]=Math.Max(max[0],v.p.x);max[1]=Math.Max(max[1],v.p.y);max[2]=Math.Max(max[2],v.p.z);
     if(i==0)w.Write(Linear(v.color));else{w.Write(v.u);w.Write(v.v);}
    }
    views.Add(new{buffer=0,byteOffset=offset,byteLength=(int)bin.Position-offset,byteStride=i==0?16:20,target=34962});
    attrs.Add(new{bufferView=i,componentType=5126,count=verts.Length,type="VEC3",min,max});
    if(i==0)attrs.Add(new{bufferView=0,byteOffset=12,componentType=5121,normalized=true,count=verts.Length,type="VEC4"});
    else attrs.Add(new{bufferView=1,byteOffset=12,componentType=5126,count=verts.Length,type="VEC2"});
    parts.Add(new{attributes=i==0?(object)new{POSITION=0,COLOR_0=1}:new{POSITION=2,TEXCOORD_0=3},material=i});
   }
   int start=(int)bin.Position;
   using(var img=new MemoryStream()){s.decal.Save(img,ImageFormat.Png);w.Write(img.ToArray());}
   views.Add(new{buffer=0,byteOffset=start,byteLength=(int)bin.Position-start});Pad(w);
   views.Add(new{buffer=0,byteOffset=(int)bin.Position,byteLength=20});
   for(int i=0;i<5;i++)w.Write(i*2f);
   attrs.Add(new{bufferView=3,componentType=5126,count=5,type="SCALAR",min=new[]{0},max=new[]{8}});
   views.Add(new{buffer=0,byteOffset=(int)bin.Position,byteLength=80});
   for(int i=0;i<5;i++){w.Write(0f);w.Write((float)Math.Sin(Math.PI*i/4));w.Write(0f);w.Write((float)Math.Cos(Math.PI*i/4));}
   attrs.Add(new{bufferView=4,componentType=5126,count=5,type="VEC4"});
   buffer=bin.ToArray();
  }
  var ext=new {KHR_materials_unlit=new Dictionary<string,string>()};
  var root=new{
   asset=new{version="2.0",generator="Pine Studio",extras=new{pineVersion=1,style=s.style,count=s.count,size=s.size}},scene=0,scenes=new[]{new{nodes=new[]{0}}},
   nodes=new[]{new{mesh=0,name="Winter tree"}},meshes=new[]{new{primitives=parts}},
   extensionsUsed=new[]{"KHR_materials_unlit"},
   materials=new object[]{
    new{extensions=ext,doubleSided=true,pbrMetallicRoughness=new{metallicFactor=0}},
    new{extensions=ext,doubleSided=true,alphaMode="MASK",alphaCutoff=.29,pbrMetallicRoughness=new{metallicFactor=0,baseColorTexture=new{index=0}}}
   },images=new[]{new{bufferView=2,mimeType="image/png"}},textures=new[]{new{source=0}},
   accessors=attrs,bufferViews=views,buffers=new[]{new{byteLength=buffer.Length}},
   animations=new[]{new{name="Turn",channels=new[]{new{sampler=0,target=new{node=0,path="rotation"}}},samplers=new[]{new{input=4,output=5,interpolation="LINEAR"}}}}
  };
  byte[] json=Encoding.UTF8.GetBytes(new JavaScriptSerializer().Serialize(root));
  int length=(json.Length+3)&~3;
  using(var writer=new BinaryWriter(dest,Encoding.UTF8,true)){
   writer.Write(0x46546c67);writer.Write(2);writer.Write(28+length+buffer.Length);
   writer.Write(length);writer.Write(0x4e4f534a);writer.Write(json);
   for(int i=json.Length;i<length;i++)writer.Write((byte)32);
   writer.Write(buffer.Length);writer.Write(0x004e4942);writer.Write(buffer);
  }
 }
}
class Gif{
 BinaryWriter w;int size;byte delay;byte[] lut;
 int[] freq=new int[32768];
 class Group{
  public List<int> colors;public int channel;public double weight;
  public Group(List<int> values,int[] f){
   colors=values;
   int total=0;foreach(var c in colors)total+=f[c];
   foreach(int sh in new[]{0,5,10}){
    int lo=32,hi=-1;foreach(int c in colors){int x=(c>>sh)&31;lo=Math.Min(lo,x);hi=Math.Max(hi,x);}
    double score=(hi-lo)*Math.Pow(total,.34)*(sh==5?1.2:1);
    if(score>weight){weight=score;channel=sh;}
   }
  }
 }
 public Gif(BinaryWriter bw,int n,int time){w=bw;size=n;delay=(byte)time;}
 void Palette(){
  var groups=new List<Group>{new Group(Enumerable.Range(0,32768).Where(c=>freq[c]>0).ToList(),freq)};
  while(groups.Count<256){
   var g=groups.OrderByDescending(a=>a.weight).First();if(g.weight==0)break;groups.Remove(g);
   var colors=g.colors.OrderBy(c=>(c>>g.channel)&31).ToList();
   int half=colors.Sum(c=>freq[c])/2,x=0,k=0;
   do{x+=freq[colors[k++]];}while(x<half&&k<colors.Count-1);
   groups.Add(new Group(colors.GetRange(0,k),freq));groups.Add(new Group(colors.GetRange(k,colors.Count-k),freq));
  }
  w.Write(Encoding.ASCII.GetBytes("GIF89a"));w.Write((short)size);w.Write((short)size);w.Write(new byte[]{247,0,0});
  int[,] palette=new int[256,3];
  for(int i=0;i<256;i++)for(int j=0;j<3;j++){
   int shift=10-5*j;
   var vals=groups[i%groups.Count].colors;
   int val=(int)Math.Round(vals.Sum(c=>((c>>shift)&31)*freq[c])*8.0/vals.Sum(c=>freq[c])+3.5);
   palette[i,j]=val;w.Write((byte)val);
  }
  w.Write(new byte[]{33,255,11});w.Write(Encoding.ASCII.GetBytes("NETSCAPE2.0"));w.Write(new byte[]{3,1,0,0,0});
  lut=new byte[32768];
  for(int c=0;c<32768;c++){
   int min=int.MaxValue,r=((c>>10)&31)*8+4,g=((c>>5)&31)*8+4,b=(c&31)*8+4;
   for(int i=0;i<256;i++){
    int dr=r-palette[i,0],dg=g-palette[i,1],db=b-palette[i,2],dist=dr*dr*3+dg*dg*4+db*db*2;
    if(dist<min){min=dist;lut[c]=(byte)i;}
   }
  }
 }
 public unsafe void Add(Bitmap b){
  var data=b.LockBits(new Rectangle(0,0,size,size),ImageLockMode.ReadOnly,PixelFormat.Format32bppRgb);
  int[] values=new int[size*size];
  for(int y=0;y<size;y++){
   byte* p=(byte*)data.Scan0+data.Stride*y;
   for(int x=0;x<size;x++,p+=4){
    int c=((p[2]>>3)<<10)|((p[1]>>3)<<5)|(p[0]>>3);values[y*size+x]=c;
    if(lut==null)freq[c]++;
   }
  }
  b.UnlockBits(data);if(lut==null)Palette();
  w.Write(new byte[]{33,249,4,4,delay,0,0,0,44,0,0,0,0});w.Write((short)size);w.Write((short)size);w.Write(new byte[]{0,8});
  Compress(values);
 }
 int leftovers,bits,nb,used;byte[] block=new byte[255];
 void Flush(){w.Write((byte)used);w.Write(block,0,used);used=0;}
 void Write(int n){
  leftovers|=n<<bits;bits+=nb;
  while(bits>=8){block[used++]=(byte)leftovers;leftovers>>=8;bits-=8;if(used==255)Flush();}
 }
 void Compress(int[] values){
  var table=new Dictionary<int,int>(4096);int next=258;
  leftovers=bits=used=0;nb=9;Write(256);int current=lut[values[0]];
  for(int i=1;i<values.Length;i++){
   int c=lut[values[i]],key=(current<<8)|c,found;
   if(table.TryGetValue(key,out found)){current=found;continue;}
   Write(current);
   if(next==(1<<nb)&&nb<12)nb++;
   if(next<=4095)table[key]=next++;
   else{Write(256);table.Clear();next=258;nb=9;}
   current=c;
  }
  Write(current);if(next==(1<<nb)&&nb<12)nb++;Write(257);
  if(bits>0)block[used++]=(byte)leftovers;if(used>0)Flush();w.Write((byte)0);
 }
}
}
