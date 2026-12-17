# 轻录屏 · Windows 音视频采集

分别控制系统声与麦克风，合成 H.264 MP4。

将 [NAudio 1.10.0](https://www.nuget.org/packages/NAudio/1.10.0) 的 .NET Framework 版 NAudio.dll 放到当前目录，确保 ffmpeg.exe 在 PATH 中。在 Windows PowerShell 运行 .\Build.ps1，再启动 Recorder.exe。仅录制获得授权的画面和声音。
