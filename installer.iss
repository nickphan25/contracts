; CONTRACTS — Inno Setup Installer Script
; Packages PyInstaller output + VC++ Redistributable into a Windows installer

[Setup]
AppName=CONTRACTS
AppVersion=1.0.0
AppPublisher=CSI Securities
DefaultDirName={autopf}\CSI\CONTRACTS
DefaultGroupName=CSI\CONTRACTS
OutputDir=installer_output
OutputBaseFilename=CONTRACTS_Setup_1.0.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
UninstallDisplayName=CONTRACTS - Hợp đồng mở TKCK

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Tạo shortcut trên Desktop"; GroupDescription: "Shortcut:"

[Files]
; Main executable
Source: "dist\CONTRACTS\CONTRACTS.exe"; DestDir: "{app}"; Flags: ignoreversion

; Internal files (libraries, data, tesseract, templates)
Source: "dist\CONTRACTS\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

; VC++ Redistributable (installed silently if needed)
Source: "redist\vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{group}\CONTRACTS"; Filename: "{app}\CONTRACTS.exe"
Name: "{group}\Uninstall CONTRACTS"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CONTRACTS"; Filename: "{app}\CONTRACTS.exe"; Tasks: desktopicon

[Run]
; Install VC++ silently (/install /quiet /norestart) — skips if already installed
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Đang cài Visual C++ Runtime..."; Flags: waituntilterminated skipifsilent

; Launch app after install
Filename: "{app}\CONTRACTS.exe"; Description: "Mở CONTRACTS ngay"; Flags: nowait postinstall skipifsilent
