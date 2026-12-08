Unicode true
!include "MUI2.nsh"

!ifndef VERSION
  !define VERSION "1.4.0"
!endif

!define PRODUCT "mpv-trsub"
Name "${PRODUCT}"
Caption "mpv-trsub Tam Paket Kurulumu"
; Dosya adi surum numarasini tasir: mpv-trsub-setup-<surum>.exe
OutFile "..\dist\mpv-trsub-setup-${VERSION}.exe"
InstallDir "$APPDATA\mpv.net"
InstallDirRegKey HKCU "Software\mpv-trsub" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUnInstDetails show

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "mpv-trsub"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "mpv.net Türkçe altyazı ve uosc tam paket kurucusu"
VIAddVersionKey "LegalCopyright" "See bundled third-party notices"

!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Turkish"

Section "trsub + uosc + mpv.net tam paket" SEC_TRSUB
  ; 0) Yalnızca bu kurulum klasöründen çalışan eski eşitleme motorlarını güvenli durdur (diğer uygulamalara dokunma)
  nsExec::ExecToLog 'powershell -NoProfile -ExecutionPolicy Bypass -Command "$$p = ''$INSTDIR\scripts\trsub\bin\''; Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $$_.ExecutablePath -and $$_.ExecutablePath.StartsWith($$p, [System.StringComparison]::OrdinalIgnoreCase) } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force -ErrorAction SilentlyContinue }"'

  ; 1) trsub Türkçe altyazı eklentisi (mpv scripts/trsub/main.lua'yı doğrudan yükler)
  Delete "$INSTDIR\scripts\trsub.lua"
  Delete "$INSTDIR\scripts\uosc.lua"
  SetOutPath "$INSTDIR\scripts\trsub"
  File /r "..\scripts\trsub\*.*"

  SetOutPath "$INSTDIR\script-opts"
  IfFileExists "$INSTDIR\script-opts\trsub.conf" trsub_config_exists
  File "..\script-opts\trsub.conf"
trsub_config_exists:

  ; 2) uosc v5.13.0 modern arayüzü + ikon fontları + alt kontrol çubuğu
  SetOutPath "$INSTDIR\scripts\uosc"
  File /r "..\scripts\uosc\*.*"

  SetOutPath "$INSTDIR\fonts"
  File "..\fonts\uosc_icons.otf"
  File "..\fonts\uosc_textures.ttf"

  SetOutPath "$INSTDIR\script-opts"
  IfFileExists "$INSTDIR\script-opts\uosc.conf" 0 uosc_conf_install
  CopyFiles /SILENT "$INSTDIR\script-opts\uosc.conf" "$INSTDIR\script-opts\uosc.conf.bak"
uosc_conf_install:
  File "..\script-opts\uosc.conf"

  ; 2b) thumbfast: mpv.net gomulu mpv alt surec baslatamadigi icin hata
  ;     iletisi cikiyordu; varsayilan olarak kapali gelir (thumbfast=no)
  IfFileExists "$INSTDIR\script-opts\thumbfast.conf" thumbfast_config_exists
  File "..\script-opts\thumbfast.conf"
thumbfast_config_exists:

  ; 3) Oynatıcı yardımcı eklentileri (siyah bar kırpma/ekran uzatma, thumbfast, autoload vb.)
  SetOutPath "$INSTDIR\scripts"
  File "..\scripts\autoload.lua"
  File "..\scripts\crop_stretch.lua"
  File "..\scripts\quality-menu.lua"
  File "..\scripts\sponsorblock.lua"
  File "..\scripts\thumbfast.lua"

  ; 4) mpv.conf ve input.conf (mevcut varsa .bak olarak yedeklenir)
  SetOutPath "$INSTDIR"
  IfFileExists "$INSTDIR\mpv.conf" 0 mpv_conf_install
  CopyFiles /SILENT "$INSTDIR\mpv.conf" "$INSTDIR\mpv.conf.bak"
mpv_conf_install:
  File "..\mpv.conf"

  IfFileExists "$INSTDIR\input.conf" 0 input_conf_install
  CopyFiles /SILENT "$INSTDIR\input.conf" "$INSTDIR\input.conf.bak"
input_conf_install:
  File "..\input.conf"

  ; 5) Belgeler ve lisanslar
  SetOutPath "$INSTDIR\trsub-docs"
  File "..\README.md"
  File "..\THIRD_PARTY_NOTICES.md"
  File "..\SYNC_ENGINES.md"
  SetOutPath "$INSTDIR\trsub-docs\licenses"
  File "..\licenses\*.txt"

  WriteUninstaller "$INSTDIR\uninstall-mpv-trsub.exe"
  WriteRegStr HKCU "Software\mpv-trsub" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\mpv-trsub" "DisplayName" "mpv-trsub"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\mpv-trsub" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\mpv-trsub" "UninstallString" '"$INSTDIR\uninstall-mpv-trsub.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\mpv-trsub" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\mpv-trsub" "NoRepair" 1
SectionEnd

Section "Uninstall"
  Delete "$INSTDIR\scripts\trsub.lua"
  RMDir /r "$INSTDIR\scripts\trsub"
  RMDir /r "$INSTDIR\scripts\uosc"
  Delete "$INSTDIR\scripts\autoload.lua"
  Delete "$INSTDIR\scripts\crop_stretch.lua"
  Delete "$INSTDIR\scripts\quality-menu.lua"
  Delete "$INSTDIR\scripts\sponsorblock.lua"
  Delete "$INSTDIR\scripts\thumbfast.lua"
  Delete "$INSTDIR\fonts\uosc_icons.otf"
  Delete "$INSTDIR\fonts\uosc_textures.ttf"
  Delete "$INSTDIR\trsub-docs\README.md"
  Delete "$INSTDIR\trsub-docs\THIRD_PARTY_NOTICES.md"
  Delete "$INSTDIR\trsub-docs\SYNC_ENGINES.md"
  Delete "$INSTDIR\trsub-docs\licenses\*.txt"
  RMDir "$INSTDIR\trsub-docs\licenses"
  RMDir "$INSTDIR\trsub-docs"
  Delete "$INSTDIR\uninstall-mpv-trsub.exe"
  DeleteRegKey HKCU "Software\mpv-trsub"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\mpv-trsub"
  RMDir "$INSTDIR\fonts"
  RMDir "$INSTDIR\scripts\trsub"
  RMDir "$INSTDIR\scripts"
  RMDir "$INSTDIR\script-opts"
  RMDir "$INSTDIR"
SectionEnd
