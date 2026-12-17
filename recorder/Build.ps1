$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path NAudio.dll)) {throw 'Place NAudio 1.10.0 (net35) DLL here first.'}
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /codepage:65001 /target:winexe /out:Recorder.exe /r:NAudio.dll audio.cs
if ($LASTEXITCODE -ne 0) {throw 'Compilation failed'}
