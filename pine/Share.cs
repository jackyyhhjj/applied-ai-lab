using System;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Collections.Specialized;
using System.Diagnostics;
using System.Windows.Forms;
namespace Pine{
class ShareDialog:Surface{
 readonly Scene scene;
 readonly View view;
 readonly double aspect;
 int mode,progress;
 bool busy,lite;
 string status="",saved="";
 static string[] types={"PNG","GIF","GLB"},names={"静态图片","旋转动图","三维模型"};
 public ShareDialog(Scene s,View v,double ratio):base("导出与分享",548,490,true){scene=s;view=v;aspect=ratio;}
 protected override void PaintUI(){
  Label("导出与分享",R(27,13,350,50),21,White,true);
  for(int i=0;i<3;i++){
   int n=i;var r=R(28+168*i,81,156,97);
   Box(r,mode==i?0x374039:Hot(r)?Hover:0x1b3036,12,mode==i?Gold:Line);
   Label(types[i],R(r.X,94,156,35),22,mode==i?Gold:White,true,1,"Segoe UI");
   Label(names[i],R(r.X,132,156,31),14,mode==i?Gold:White,false,1);
   if(!busy)Bind(r,()=>{mode=n;status=saved="";});
  }
  string[] head={"当前视角  ·  长边 1920 像素",lite?"完整树景  ·  320 × 320  ·  7.68 秒循环":"完整树景  ·  512 × 512  ·  8 秒循环","立体树与挂件  ·  含 8 秒旋转动画"};
  string[] note={"复制图片后，在微信或其他聊天窗口按 Ctrl + V 粘贴。","复制的是 GIF 文件。聊天软件可能会把动图显示为附件。","可拖回松间礼物继续编辑，也可用 GLB 查看器打开。"};
  string[] note2={"图片保留当前的旋转角度、缩放比例、灯光和雪景。","动图从当前角度开始，自动回到全景并转一圈。","模型内含裁片贴图，不含背景、飘雪、光晕或声音。"};
  Label(head[mode],R(28,197,496,35),16,White,true);
  Label(note[mode],R(28,240,496,29),14,Muted);Label(note2[mode],R(28,272,496,29),14,Muted);
  if(mode==1&&!busy)Toggle(R(389,198,130,34),"小尺寸",lite,()=>{lite=!lite;saved=status="";});
  if(busy){
   Box(R(28,344,492,5),Line,2);Box(R(28,344,Math.Max(7,4.92f*progress),5),Gold,2);
   Label("正在制作"+names[mode]+"…",R(28,361,492,28),13,Gold);
  }else{
   Label(status,R(28,323,492,36),14,Gold);
   if(saved!="")Link(R(28,357,195,28),"在文件夹中显示",Locate);
  }
  Button(R(28,409,94,48),"关闭",Close,false,"",!busy);
  Button(R(150,409,155,48),"另存为…",()=>Run(false),false,"",!busy);
  Button(R(317,409,203,48),mode==0?"复制图片":"复制 "+types[mode]+" 文件",()=>Run(true),true,"",!busy);
 }
 void Locate(){try{Process.Start("explorer.exe","/select,\""+saved+"\"");}catch{MessageBox.Show(saved);}}
 protected override void OnFormClosing(FormClosingEventArgs e){if(busy)e.Cancel=true;base.OnFormClosing(e);}
 async void Run(bool copy){
  if(busy)return;
  string ext=types[mode].ToLowerInvariant(),name="松间礼物-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"."+ext;
  string path=null;
  if(!copy){
   using(var dialog=new SaveFileDialog{Filter=types[mode]+" "+names[mode]+"|*."+ext,FileName=name,DefaultExt=ext,AddExtension=true,OverwritePrompt=true}){
    if(dialog.ShowDialog(this)!=DialogResult.OK)return;
    path=dialog.FileName;
   }
  }
  busy=true;progress=0;status=saved="";Invalidate();
  try{
   if(copy&&mode==0){
    var img=await Task.Run(()=>{using(var r=new Renderer())return Export.Still(r,scene,view,aspect);});
    using(img)Clipboard.SetImage(img);
    status="图片已复制，可到聊天窗口粘贴。";
   }else{
    if(copy){
     var dir=Path.Combine(Path.GetTempPath(),"PineStudio",Guid.NewGuid().ToString("N").Substring(0,10));Directory.CreateDirectory(dir);path=Path.Combine(dir,name);
    }
    await Task.Run(()=>Export.Save(path,mode,scene,view,aspect,k=>{if(k%3==0)BeginInvoke((Action)(()=>{progress=k;Invalidate();}));},lite));
    saved=path;
    if(copy){
     Clipboard.SetFileDropList(new StringCollection{path});
     status="已复制 "+types[mode]+" 文件，可到聊天窗口粘贴。";
    }else status="已保存 "+Path.GetFileName(path);
   }
  }catch(Exception ex){status="操作未完成，请重试或选择其他保存位置。";MessageBox.Show(this,ex.Message,"导出提示");}
  finally{busy=false;Invalidate();}
 }
}
}
