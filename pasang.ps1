# Pemasang Panggung Dalang. Dijalankan lewat Pasang.bat; aman diulang (yang sudah ada dilewati).
#   -Periksa    hanya melihat apa yang kurang, tidak memasang apa pun
param([switch]$Periksa, [switch]$TanpaPintasan)
$ErrorActionPreference = 'Stop'
$akar = $PSScriptRoot
Set-Location $akar

function Write-Tahap($teks) { Write-Host "`n== $teks" -ForegroundColor Cyan }
function Stop-Pasang($teks) { Write-Host "`nBERHENTI: $teks" -ForegroundColor Red; exit 1 }
function Update-Jalur {
    # program yang baru dipasang winget belum ada di PATH jendela ini
    $mesin = [Environment]::GetEnvironmentVariable('Path', 'Machine'); $saya = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = (@($env:Path, $mesin, $saya, "$env:LOCALAPPDATA\Microsoft\WinGet\Links", "$env:USERPROFILE\.local\bin") | Where-Object { $_ }) -join ';'
}
function Find-Python {
    # python.exe bawaan Windows bisa hanya pintasan ke Microsoft Store, jadi versinya benar-benar ditanyakan
    foreach ($c in @(@('py', '-3.12'), @('python'), @('py', '-3.13'), @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"))) {
        if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { continue }
        $sisa = @($c | Select-Object -Skip 1)
        try { $v = & $c[0] @sisa -c 'import sys; print(sys.executable if (3,12) <= sys.version_info[:2] <= (3,13) else str())' 2>$null } catch { $v = '' }
        if ($LASTEXITCODE -eq 0 -and $v) { return "$v".Trim() }
    }
    return ''
}

Update-Jalur
$program = @(
    @{ Nama = 'Node.js';     Ada = { [bool](Get-Command node -ErrorAction SilentlyContinue) };   Id = 'OpenJS.NodeJS.LTS' },
    @{ Nama = 'FFmpeg';      Ada = { [bool](Get-Command ffmpeg -ErrorAction SilentlyContinue) }; Id = 'Gyan.FFmpeg' },
    @{ Nama = 'Python 3.12'; Ada = { [bool](Find-Python) };                                      Id = 'Python.Python.3.12' },
    @{ Nama = 'Git';         Ada = { [bool](Get-Command git -ErrorAction SilentlyContinue) };    Id = 'Git.Git' },
    @{ Nama = 'Claude Code'; Ada = { [bool](Get-Command claude -ErrorAction SilentlyContinue) }; Id = 'Anthropic.ClaudeCode' }
)
$venv = Join-Path $akar '.venv\Scripts\python.exe'
$remotion = Join-Path $akar 'racik\remotion'

Write-Tahap 'Program yang dibutuhkan'
$kurang = @()
foreach ($p in $program) {
    $ada = & $p.Ada
    Write-Host ("  {0,-12} {1}" -f $p.Nama, $(if ($ada) { 'sudah ada' } else { 'belum ada' }))
    if (-not $ada) { $kurang += $p }
}
if ($Periksa) {
    Write-Host ("  {0,-12} {1}" -f 'Paket Python', $(if (Test-Path $venv) { 'sudah ada' } else { 'belum ada' }))
    Write-Host ("  {0,-12} {1}" -f 'Mesin video', $(if (Test-Path "$remotion\node_modules\remotion") { 'sudah ada' } else { 'belum ada' }))
    Write-Host "`nHanya memeriksa; tidak ada yang dipasang."
    exit 0
}
if ($kurang.Count) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Stop-Pasang 'winget tidak ada. Pasang "App Installer" dari Microsoft Store, lalu jalankan lagi.' }
    foreach ($p in $kurang) {
        Write-Host "  Memasang $($p.Nama) dari winget ($($p.Id))..."
        & winget install --id $p.Id --exact --source winget --accept-source-agreements --accept-package-agreements
        Update-Jalur
        if (-not (& $p.Ada)) { Stop-Pasang "$($p.Nama) belum terbaca. Tutup jendela ini, lalu ulangi pemasangannya." }
    }
}

Write-Tahap 'Paket Python'
if (-not (Test-Path $venv)) {
    & (Find-Python) -m venv (Join-Path $akar '.venv')
    if ($LASTEXITCODE -ne 0) { Stop-Pasang 'Lingkungan Python gagal dibuat.' }
}
& $venv -m pip install --disable-pip-version-check -q -r (Join-Path $akar 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Stop-Pasang 'Paket Python gagal dipasang. Periksa internet, lalu jalankan lagi.' }

Write-Tahap 'Mesin video (Remotion)'
if (-not (Test-Path "$remotion\node_modules\remotion")) {
    Push-Location $remotion
    try { & npm.cmd ci --no-fund --no-audit; $kode = $LASTEXITCODE } finally { Pop-Location }
    if ($kode -ne 0) { Stop-Pasang 'Mesin video gagal dipasang. Periksa internet, lalu jalankan lagi.' }
} else { Write-Host '  sudah ada' }

if (-not (Test-Path (Join-Path $akar '.env'))) { Copy-Item (Join-Path $akar '.env.example') (Join-Path $akar '.env') }

if (-not $TanpaPintasan) {
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Panggung Dalang.lnk'))
    $exe = Join-Path $akar 'Panggung Dalang.exe'                    # tanpa exe (dihapus antivirus, misalnya) pintasannya tetap jalan lewat .bat
    $lnk.TargetPath = if (Test-Path $exe) { $exe } else { Join-Path $akar 'Buka Panggung.bat' }
    $lnk.IconLocation = Join-Path $akar 'peluncur\panggung.ico'; $lnk.WorkingDirectory = $akar; $lnk.Save()
}
Write-Host "`nSelesai. Buka lewat pintasan `"Panggung Dalang`" di layar utama, atau klik dua kali `"Panggung Dalang.exe`"." -ForegroundColor Green
exit 0
