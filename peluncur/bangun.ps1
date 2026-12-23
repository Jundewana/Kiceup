# Membangun "Panggung Dalang.exe" dari Panggung.cs dan panggung.ico, dengan csc bawaan Windows. Jalankan sesudah mengubah Panggung.cs.
$ErrorActionPreference = 'Stop'
$akar = Split-Path $PSScriptRoot
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe' }
& $csc /nologo /target:winexe /optimize+ /codepage:65001 "/win32icon:$PSScriptRoot\panggung.ico" /r:System.Windows.Forms.dll /r:System.Drawing.dll "/out:$akar\Panggung Dalang.exe" "$PSScriptRoot\Panggung.cs"
exit $LASTEXITCODE
