; Builds ChannelMirror-Setup.exe. Run build_windows.ps1 first to produce
; dist\ChannelMirror.exe, then compile this script with Inno Setup (ISCC.exe
; or the Inno Setup GUI).
#define MyAppName "Channel Mirror"
#define MyAppVersion "1.0.0"
#define MyAppExeName "ChannelMirror.exe"

[Setup]
AppId={{B6E2B6B0-6E62-4C2B-9B16-9C2B6E62B6B0}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=output
OutputBaseFilename=ChannelMirror-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
; The app never writes to its own install directory (config/state live
; under %APPDATA%), so a per-machine Program Files install is safe.

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\ChannelMirror.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Channel Mirror - User Guide.pdf"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{group}\{#MyAppName} User Guide"; Filename: "{app}\Channel Mirror - User Guide.pdf"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"
Name: "downloadbrowser"; Description: "Download Terabox browser components now (~150 MB, needs internet -- can also do this later from the app)"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Run]
; A plain Task checkbox (rather than a Pascal Script MsgBox) so this step
; is correctly skipped -- not blocked waiting for a click -- during
; /SILENT or /VERYSILENT installs.
Filename: "{app}\{#MyAppExeName}"; Parameters: "--bootstrap"; StatusMsg: "Downloading Terabox browser components..."; Flags: runhidden waituntilterminated; Tasks: downloadbrowser
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
