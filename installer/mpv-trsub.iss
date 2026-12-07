#define ProductName "mpv-trsub"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{4F4370D8-5B17-44F8-9A48-7A5B00000001}
AppName={#ProductName}
AppVersion={#AppVersion}
AppPublisher=BlackDamage-Plugin
DefaultDirName={userappdata}\mpv.net
DefaultGroupName=mpv-trsub
DefaultTypeName=trsub
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist
OutputBaseFilename=mpv-trsub-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
Uninstallable=yes

[Types]
Name: "full"; Description: "mpv.net tam paket (uosc + trsub + yardımcı betikler)"; Flags: iscustom
Name: "trsub"; Description: "Sadece Türkçe altyazı eklentisi"

[Components]
Name: "trsub"; Description: "trsub altyazı eklentisi"; Types: full trsub; Flags: fixed
Name: "uosc"; Description: "uosc arayüzü ve ikon fontları"; Types: full
Name: "extras"; Description: "Ek mpv betikleri ve örnek ayarlar"; Types: full

[Dirs]
Name: "{app}\scripts"; Components: trsub
Name: "{app}\script-opts"; Components: trsub

[Files]
Source: "..\scripts\trsub.lua"; DestDir: "{app}\scripts"; Flags: ignoreversion; Components: trsub
Source: "..\scripts\trsub\*"; DestDir: "{app}\scripts\trsub"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "__pycache__\*,*.pyc"; Components: trsub
Source: "..\script-opts\trsub.conf"; DestDir: "{app}\script-opts"; Flags: onlyifdoesntexist
Source: "..\scripts\uosc\*"; DestDir: "{app}\scripts\uosc"; Flags: ignoreversion recursesubdirs createallsubdirs; Components: uosc
Source: "..\fonts\*"; DestDir: "{app}\fonts"; Flags: ignoreversion recursesubdirs createallsubdirs; Components: uosc
Source: "..\script-opts\uosc.conf"; DestDir: "{app}\script-opts"; Flags: onlyifdoesntexist; Components: uosc
Source: "..\scripts\*.lua"; DestDir: "{app}\scripts"; Flags: ignoreversion; Excludes: "trsub.lua"; Components: extras
Source: "..\mpv.conf"; DestDir: "{app}"; Flags: onlyifdoesntexist; Components: extras
Source: "..\input.conf"; DestDir: "{app}"; Flags: onlyifdoesntexist; Components: extras
Source: "..\README.md"; DestDir: "{app}\trsub-docs"; DestName: "README.md"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}\trsub-docs"; Flags: ignoreversion
Source: "..\licenses\*"; DestDir: "{app}\trsub-docs\licenses"; Flags: ignoreversion recursesubdirs createallsubdirs

