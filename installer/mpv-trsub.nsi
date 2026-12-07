Unicode true
!include "MUI2.nsh"

!ifndef VERSION
  !define VERSION "1.0.0"
!endif

!define PRODUCT "mpv-trsub"
Name "${PRODUCT}"
Caption "mpv-trsub Kurulumu"
OutFile "..\dist\mpv-trsub-setup.exe"
InstallDir "$APPDATA\mpv.net"
InstallDirRegKey HKCU "Software\mpv-trsub" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUnInstDetails show

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "mpv-trsub"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "mpv Türkçe altyazı kurucusu"
VIAddVersionKey "LegalCopyright" "See bundled third-party notices"

!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Turkish"

Section "trsub Türkçe altyazı eklentisi" SEC_TRSUB
  SetOutPath "$INSTDIR\scripts"
  File "..\scripts\trsub.lua"
  SetOutPath "$INSTDIR\scripts\trsub"
  File /r "..\scripts\trsub\*.*"

  SetOutPath "$INSTDIR\script-opts"
  IfFileExists "$INSTDIR\script-opts\trsub.conf" trsub_config_exists
  File "..\script-opts\trsub.conf"
trsub_config_exists:

  SetOutPath "$INSTDIR\trsub-docs"
  File "..\README.md"
  File "..\THIRD_PARTY_NOTICES.md"
  SetOutPath "$INSTDIR\trsub-docs\licenses"
  File "..\licenses\uosc-LGPL.txt"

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
  Delete "$INSTDIR\trsub-docs\README.md"
  Delete "$INSTDIR\trsub-docs\THIRD_PARTY_NOTICES.md"
  Delete "$INSTDIR\trsub-docs\licenses\uosc-LGPL.txt"
  RMDir "$INSTDIR\trsub-docs\licenses"
  RMDir "$INSTDIR\trsub-docs"
  Delete "$INSTDIR\uninstall-mpv-trsub.exe"
  DeleteRegKey HKCU "Software\mpv-trsub"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\mpv-trsub"
  RMDir "$INSTDIR\scripts\trsub"
  RMDir "$INSTDIR\scripts"
  RMDir "$INSTDIR\script-opts"
  RMDir "$INSTDIR"
SectionEnd
