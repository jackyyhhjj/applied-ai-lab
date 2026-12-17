$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$wpf = Join-Path (Split-Path $compiler) 'WPF'
& $compiler /r:"$wpf\PresentationCore.dll" /r:"$wpf\WindowsBase.dll" /r:System.Xaml.dll /nologo /target:winexe /optimize+ /unsafe /platform:x64 /win32icon:Pine.ico /out:PineStudio.exe /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.Web.Extensions.dll Art.cs Render.cs Model.cs Export.cs UI.cs Crop.cs Main.cs Share.cs
if ($LASTEXITCODE -ne 0) { throw "编译失败" }
