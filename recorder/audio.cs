using NAudio.CoreAudioApi;using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Drawing;
using System.Runtime.InteropServices;
using NAudio.Wave;
using System.IO.Pipes;
class Feed:IDisposable{
 WasapiCapture cap;
 NamedPipeServerStream pipe;
 volatile bool done;
 BufferedWaveProvider buffer;
 public string Input;
 public Feed(bool mic){
 try{
 cap=mic?new WasapiCapture():new WasapiLoopbackCapture();
 var f=cap.WaveFormat;
 string name="rec"+Guid.NewGuid().ToString("N");
 pipe=new NamedPipeServerStream(name,PipeDirection.Out,1,PipeTransmissionMode.Byte,PipeOptions.Asynchronous);
 buffer=new BufferedWaveProvider(f){DiscardOnBufferOverflow=true,ReadFully=true};
 cap.DataAvailable+=delegate(object sender,WaveInEventArgs e){buffer.AddSamples(e.Buffer,0,e.BytesRecorded);};
 cap.StartRecording();
 Input=" -thread_queue_size 128 -probesize 32 -analyzeduration 0 -f "+(f.BitsPerSample==32?"f32le":"s16le")+" -ar "+f.SampleRate+" -ac "+f.Channels+@" -i \\.\pipe\"+name;
 System.Threading.Tasks.Task.Factory.StartNew(Pump);
 }catch{Dispose();throw;}
 }
 void Pump(){
 try{
 pipe.WaitForConnection();
 var clock=Stopwatch.StartNew();
 var data=new byte[buffer.WaveFormat.AverageBytesPerSecond/50];
 buffer.ClearBuffer();int next=40;
 while(!done){
 if(clock.ElapsedMilliseconds<next){System.Threading.Thread.Sleep(4);continue;}
 buffer.Read(data,0,data.Length);pipe.Write(data,0,data.Length);next+=20;
 }
 }catch{}
 }
 public void Dispose(){done=true;if(pipe!=null)pipe.Dispose();if(cap!=null)cap.Dispose();}
}
class Recorder:Form{
[DllImport("user32.dll")] static extern bool SetProcessDPIAware();
[DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h,int id,uint mods,uint key);
[DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h,int id);
string config=Path.Combine(Application.StartupPath,"settings.txt"),file,err="";
TextBox folder=new TextBox();
ComboBox size,rate,fps;
Button start=new Button(),browse=new Button();
Label status;
Process proc;
bool stopping,quit,hot;
Stopwatch watch=new Stopwatch();
Timer timer=new Timer();
T Put<T>(T c,string s,int x,int y,int w,int h) where T:Control{
 c.Text=s;c.SetBounds(x,y,w,h);Controls.Add(c);return c;
}
ComboBox Choice(string name,int x,string items,int i){
 Put(new Label(),name,x,109,150,25);
 var c=Put(new ComboBox(),"",x,136,144,32);
 c.DropDownStyle=ComboBoxStyle.DropDownList;c.Items.AddRange(items.Split('|'));c.SelectedIndex=i;return c;
}
CheckBox sys=new CheckBox(),mic=new CheckBox();
System.Collections.Generic.List<Feed> feeds=new System.Collections.Generic.List<Feed>();
void Clean(){foreach(var f in feeds)f.Dispose();feeds.Clear();}
Recorder(){
 Text="轻录屏";Font=new Font("Microsoft YaHei UI",10);BackColor=Color.White;
 ClientSize=new Size(520,320);FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;
 Put(new Label(),"保存位置",24,20,120,24);
 Put(folder,Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),24,49,371,30);
 Put(browse,"选择目录",402,45,90,34).Click+=delegate{
 using(var d=new FolderBrowserDialog()){d.SelectedPath=folder.Text;if(d.ShowDialog()==DialogResult.OK)folder.Text=d.SelectedPath;}};
 size=Choice("清晰度上限",24,"原始分辨率|2160p|1440p|1080p|720p|480p",3);
 rate=Choice("目标码率 (Mbps)",186,"1|2|3|4|6|8|10|12|16|20|30|50",3);
 fps=Choice("帧率 (FPS)",348,"15|24|25|30|50|60",3);
 try{var a=File.ReadAllLines(config);if(a.Length>=4){folder.Text=a[0];size.SelectedItem=a[1];rate.SelectedItem=a[2];fps.SelectedItem=a[3];}}catch{}
 Put(sys,"电脑声音",24,181,144,27).Checked=true;
 Put(mic,"麦克风",186,181,144,27);
 Put(new Label(),"主屏幕 · MP4",348,184,144,26);
 try{var a=File.ReadAllLines(config);if(a.Length>=6){sys.Checked=a[4]=="True";mic.Checked=a[5]=="True";}}catch{}
 Put(start,"开始录制",24,218,468,48);start.BackColor=Color.FromArgb(35,85,190);start.ForeColor=Color.White;start.FlatStyle=FlatStyle.Flat;start.Click+=delegate{Toggle();};
 hot=RegisterHotKey(Handle,1,0x4003,82);
 status=Put(new Label(),Hint(),24,277,480,32);
 timer.Interval=250;timer.Tick+=delegate{
 if(proc==null)return;
 if(proc.HasExited){
 proc.WaitForExit();Clean();bool ok=stopping && proc.ExitCode==0 && File.Exists(file) && new FileInfo(file).Length>0;
 proc.Dispose();proc=null;stopping=false;Lock(false);WindowState=FormWindowState.Normal;
 if(!ok){quit=false;MessageBox.Show("录制异常，请检查目录和磁盘空间。\n"+err);}
 else status.Text="已保存 "+Path.GetFileName(file)+"   ·   "+Hint();
 if(quit)Close();return;}
 if(!stopping)Text="● 录制中 "+watch.Elapsed.ToString(@"hh\:mm\:ss")+"   "+Hint();
 };timer.Start();
 FormClosing+=delegate(object o,FormClosingEventArgs e){if(proc!=null){e.Cancel=true;quit=true;Toggle();}else{Save();if(hot)UnregisterHotKey(Handle,1);}};
}
string Hint(){return hot?"Ctrl + Alt + R  开始 / 停止":"快捷键注册失败，请使用按钮";}
void Save(){try{File.WriteAllLines(config,new[]{folder.Text,size.Text,rate.Text,fps.Text,sys.Checked.ToString(),mic.Checked.ToString()});}catch{}}
void Lock(bool on){
 foreach(Control c in new Control[]{folder,browse,size,rate,fps,sys,mic})c.Enabled=!on;
 start.Enabled=true;start.Text=on?"停止并保存":"开始录制";start.BackColor=on?Color.Firebrick:Color.FromArgb(35,85,190);Text="轻录屏";status.Text=Hint();
}
protected override void WndProc(ref Message m){if(m.Msg==0x312 && start.Enabled)Toggle();base.WndProc(ref m);}
void Toggle(){
 if(stopping)return;
 if(proc!=null){stopping=true;start.Enabled=false;Text="正在保存…";System.Threading.Thread.Sleep(40);try{proc.StandardInput.WriteLine("q");proc.StandardInput.Flush();}catch{}return;}
 try{
 if(!Directory.Exists(folder.Text))throw new Exception("请选择有效目录");
 Save();err="";file=Path.Combine(Path.GetFullPath(folder.Text),"录屏_"+DateTime.Now.ToString("yyyyMMdd_HHmmss_fff")+".mp4");
 var b=Screen.PrimaryScreen.Bounds;int h=size.SelectedIndex==0?b.Height:Math.Min(b.Height,int.Parse(size.Text.TrimEnd('p')));
 h=h/2*2;int w=(int)Math.Round(b.Width*(double)h/b.Height/2)*2;
 if(sys.Checked)feeds.Add(new Feed(false));
 if(mic.Checked)feeds.Add(new Feed(true));
 string inputs="",audio=" -an";
 foreach(var feed in feeds)inputs+=feed.Input;
 if(feeds.Count>0)audio=(feeds.Count==2?" -filter_complex \"[1:a][2:a]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]\" -map 0:v -map [a]":" -map 0:v -map 1:a")+" -c:a aac -b:a 160k -ac 2";
 string args="-hide_banner -loglevel error -n -f gdigrab -framerate "+fps.Text+" -video_size "+b.Width+"x"+b.Height+" -i desktop"+inputs+" -vf scale="+w+":"+h+":flags=fast_bilinear"+audio+" -c:v libx264 -preset veryfast -tune zerolatency -threads 4 -pix_fmt yuv420p -b:v "+rate.Text+"M -g "+(2*int.Parse(fps.Text))+" -movflags +frag_keyframe+empty_moov+default_base_moof \""+file+"\"";
 var p=new Process();p.StartInfo=new ProcessStartInfo(@"ffmpeg.exe",args){UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardError=true};
 p.ErrorDataReceived+=delegate(object sender,DataReceivedEventArgs e){if(e.Data!=null && err.Length<600)err+=e.Data+"\n";};
 p.Start();proc=p;p.BeginErrorReadLine();watch.Restart();Lock(true);if(hot)WindowState=FormWindowState.Minimized;
 }catch(Exception e){Clean();MessageBox.Show(e.Message);}
}
[STAThread] static void Main(){SetProcessDPIAware();Application.EnableVisualStyles();bool first;using(var m=new System.Threading.Mutex(true,"Local\\LightRecD2026",out first)){if(first)Application.Run(new Recorder());else MessageBox.Show("轻录屏已打开，请从任务栏切换。");}}
}


