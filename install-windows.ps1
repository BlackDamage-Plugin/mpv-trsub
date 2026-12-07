# trsub kurulum betiği (Windows / mpv.net veya mpv)
# Kullanım:  Sağ tık → "Run with PowerShell"   veya   powershell -ExecutionPolicy Bypass -File .\install-windows.ps1
param(
    [string]$Target = ""   # boş: otomatik (mpv.net varsa onu, yoksa mpv). Elle: "$env:APPDATA\mpv.net" veya "$env:APPDATA\mpv"
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not $Target) {
    if (Test-Path "$env:APPDATA\mpv.net") { $Target = "$env:APPDATA\mpv.net" }
    elseif (Test-Path "$env:APPDATA\mpv") { $Target = "$env:APPDATA\mpv" }
    else { $Target = "$env:APPDATA\mpv.net" }
}
Write-Host "Hedef klasör: $Target"
New-Item -ItemType Directory -Force -Path "$Target\scripts" | Out-Null
New-Item -ItemType Directory -Force -Path "$Target\script-opts" | Out-Null

# script klasörü (üzerine yazar — güncelleme için)
if (Test-Path "$Target\scripts\trsub") { Remove-Item -Recurse -Force "$Target\scripts\trsub" }
Copy-Item -Recurse -Force "$here\scripts\trsub" "$Target\scripts\trsub"
Get-ChildItem -Recurse "$Target\scripts\trsub" -Include "__pycache__" -Directory | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

# ayar dosyası (varsa dokunma)
if (-not (Test-Path "$Target\script-opts\trsub.conf")) {
    Copy-Item "$here\script-opts\trsub.conf" "$Target\script-opts\trsub.conf"
    Write-Host "trsub.conf kopyalandı: $Target\script-opts\trsub.conf"
} else {
    Write-Host "trsub.conf zaten var, korundu."
}

# Python kontrolü
$py = $null
foreach ($cand in @("python", "py", "python3")) {
    try {
        $out = & $cand -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])" 2>$null
        if ($LASTEXITCODE -eq 0 -and [int]$out -ge 307) { $py = $cand; break }
    } catch {}
}
if ($py) { Write-Host "Python bulundu: $py" -ForegroundColor Green }
else { Write-Host "UYARI: Python 3.7+ bulunamadı. https://www.python.org/downloads/ → kurulumda 'Add python.exe to PATH' işaretle." -ForegroundColor Yellow }

# 7-Zip / WinRAR kontrolü (RAR için)
$rar = (Get-Command 7z -ErrorAction SilentlyContinue) -or (Test-Path "$env:ProgramFiles\7-Zip\7z.exe") -or (Test-Path "$env:ProgramFiles\WinRAR\WinRAR.exe")
if ($rar) { Write-Host "RAR aracı bulundu (7-Zip/WinRAR)." -ForegroundColor Green }
else { Write-Host "Not: 7-Zip veya WinRAR yok; RAR'lı altyazılar (Onsraman) için Windows'un yerleşik tar'ı denenir. 7-Zip önerilir: https://7-zip.org" -ForegroundColor Yellow }

Write-Host ""
Write-Host "Kurulum tamam. mpv.net'i yeniden başlat; bir film aç → Ctrl+T menü." -ForegroundColor Cyan
Write-Host "Ayarlar / API anahtarları: $Target\script-opts\trsub.conf"
Write-Host "Sorun olursa log: $Target\trsub.log   |   test: python `"$Target\scripts\trsub\backend\trsub.py`" selftest"
