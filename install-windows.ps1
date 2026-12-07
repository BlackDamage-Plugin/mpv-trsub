# mpv.net / mpv tam paket kurulum betiği (trsub + uosc + crop_stretch + tum eklentiler)
# Kullanım:  KURULUM.bat dosyasına çift tıkla
#            veya: powershell -ExecutionPolicy Bypass -File .\install-windows.ps1
#            sadece trsub için: .\install-windows.ps1 -OnlyTrsub
param(
    [string]$Target = "",     # boş: otomatik (mpv.net varsa onu, yoksa mpv). Elle: "$env:APPDATA\mpv.net"
    [switch]$OnlyTrsub = $false
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not $Target) {
    if (Test-Path "$env:APPDATA\mpv.net") { $Target = "$env:APPDATA\mpv.net" }
    elseif (Test-Path "$env:APPDATA\mpv") { $Target = "$env:APPDATA\mpv" }
    else { $Target = "$env:APPDATA\mpv.net" }
}
Write-Host "Hedef klasör: $Target" -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path "$Target\scripts" | Out-Null
New-Item -ItemType Directory -Force -Path "$Target\script-opts" | Out-Null

function Backup-And-Copy($src, $dst, [switch]$KeepExisting) {
    if (-not (Test-Path $src)) { return }
    if (Test-Path $dst) {
        if ($KeepExisting) {
            Write-Host "  Korundu: $dst"
            return
        }
        $srcHash = (Get-FileHash $src -Algorithm SHA256).Hash
        $dstHash = (Get-FileHash $dst -Algorithm SHA256).Hash
        if ($srcHash -ne $dstHash) {
            $bak = "$dst.bak"
            Copy-Item $dst $bak -Force
            Write-Host "  Yedeklendi: $bak" -ForegroundColor DarkGray
        }
    }
    Copy-Item $src $dst -Force
    Write-Host "  Kopyalandı: $(Split-Path -Leaf $dst)"
}

# 1) trsub (her zaman güncellenir)
Write-Host "`n[1/4] trsub (Türkçe altyazı eklentisi) kuruluyor..." -ForegroundColor White
if (Test-Path "$Target\scripts\trsub") { Remove-Item -Recurse -Force "$Target\scripts\trsub" }
Copy-Item -Recurse -Force "$here\scripts\trsub" "$Target\scripts\trsub"
Get-ChildItem -Recurse "$Target\scripts\trsub" -Include "__pycache__" -Directory | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Backup-And-Copy "$here\script-opts\trsub.conf" "$Target\script-opts\trsub.conf" -KeepExisting

if (-not $OnlyTrsub) {
    # 2) uosc arayüzü + ikon fontları + uosc.conf
    Write-Host "`n[2/4] uosc arayüzü, ikon fontları ve kontrol çubuğu kuruluyor..." -ForegroundColor White
    if (Test-Path "$here\scripts\uosc") {
        if (Test-Path "$Target\scripts\uosc") { Remove-Item -Recurse -Force "$Target\scripts\uosc" }
        Copy-Item -Recurse -Force "$here\scripts\uosc" "$Target\scripts\uosc"
        Write-Host "  Kopyalandı: scripts\uosc\"
    }
    if (Test-Path "$here\fonts") {
        New-Item -ItemType Directory -Force -Path "$Target\fonts" | Out-Null
        Copy-Item -Recurse -Force "$here\fonts\*" "$Target\fonts\"
        Write-Host "  Kopyalandı: fonts\ (uosc ikonları)"
    }
    Backup-And-Copy "$here\script-opts\uosc.conf" "$Target\script-opts\uosc.conf"

    # 3) Diğer Lua eklentileri (crop_stretch, autoload, quality-menu, sponsorblock, thumbfast)
    Write-Host "`n[3/4] Oynatıcı eklentileri kuruluyor (ekran uzatma, siyah bar kırpma, thumbfast vb.)..." -ForegroundColor White
    Get-ChildItem -Path "$here\scripts" -Filter "*.lua" -File | ForEach-Object {
        Copy-Item $_.FullName "$Target\scripts\$($_.Name)" -Force
        Write-Host "  Kopyalandı: scripts\$($_.Name)"
    }

    # 4) mpv.conf ve input.conf (kısayollar + konum kaydetme)
    Write-Host "`n[4/4] Oynatıcı ayarları ve kısayollar (mpv.conf, input.conf) kuruluyor..." -ForegroundColor White
    Backup-And-Copy "$here\mpv.conf" "$Target\mpv.conf"
    Backup-And-Copy "$here\input.conf" "$Target\input.conf"
}

# Python kontrolü
Write-Host ""
$py = $null
foreach ($cand in @("python", "py", "python3")) {
    try {
        $out = & $cand -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])" 2>$null
        if ($LASTEXITCODE -eq 0 -and [int]$out -ge 307) { $py = $cand; break }
    } catch {}
}
if ($py) { Write-Host "Python bulundu: $py" -ForegroundColor Green }
else { Write-Host "UYARI: Python 3.7+ bulunamadı. https://www.python.org/downloads/ → kurulumda 'Add python.exe to PATH' işaretle." -ForegroundColor Yellow }

# 7-Zip / WinRAR kontrolü (RAR/7z için)
$rar = (Get-Command 7z -ErrorAction SilentlyContinue) -or (Test-Path "$env:ProgramFiles\7-Zip\7z.exe") -or (Test-Path "$env:ProgramFiles\WinRAR\WinRAR.exe")
if ($rar) { Write-Host "Arşiv aracı bulundu (7-Zip/WinRAR)." -ForegroundColor Green }
else { Write-Host "Not: 7-Zip veya WinRAR yok; RAR/7z arşivleri için 7-Zip önerilir: https://7-zip.org" -ForegroundColor Yellow }

Write-Host ""
Write-Host "Kurulum tamam! mpv.net'i kapatıp yeniden aç." -ForegroundColor Cyan
Write-Host "  • Alt çubukta: 文A (Türkçe Altyazı), Oynat/Duraklat, Hız, Ekrana Uzat (E), Kırparak Doldur (W), Otomatik Kırp (C)"
Write-Host "  • Kısayollar : Ctrl+T altyazı menüsü · W/E/C görüntü kırp/uzat · Alt+0/KP5 sıfırla"
Write-Host "  • Ayarlar    : $Target\script-opts\trsub.conf"
Write-Host "  • Test       : python `"$Target\scripts\trsub\backend\trsub.py`" selftest"
