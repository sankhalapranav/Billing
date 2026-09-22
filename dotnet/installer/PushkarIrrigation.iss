; Pushkar Irrigation -- Windows installer (Inno Setup 6)
;
; Wraps the self-contained win-x64 `dotnet publish` output into a normal
; Windows Setup.exe: Start Menu shortcut, optional Desktop icon, and an
; uninstaller registered in Add/Remove Programs -- the same install
; experience as any other Windows application. This is what end users
; actually run; they never see a command prompt, at install time or
; afterwards, because the app itself is a WinExe (MAUI/WinUI3), not a
; console app.
;
; Build with build_installer.bat (in the dotnet\ folder, one level up
; from this file), which runs `dotnet publish` first and then invokes
; ISCC (Inno Setup's command-line compiler) on this script. Inno Setup 6
; itself (free) is a prerequisite on the BUILD machine only, from
; https://jrsoftware.org/isdl.php -- it is not needed on the machine
; that later runs PushkarIrrigationSetup.exe.

#define MyAppName "Pushkar Irrigation"
#define MyAppVersion "1.0"
#define MyAppPublisher "Pushkar Irrigation"
#define MyAppExeName "PushkarIrrigation.Maui.exe"
#define MyPublishDir "..\src\PushkarIrrigation.Maui\bin\Release\net10.0-windows10.0.19041.0\win-x64\publish"

[Setup]
; Fixed GUID so re-running the installer with a newer version upgrades
; the existing install instead of creating a second, side-by-side one.
AppId={{B910ABF5-CD26-45EF-BF49-51C4FF64A779}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=.
OutputBaseFilename=PushkarIrrigationSetup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; x64compatible (Inno Setup 6.3+) covers both native x64 and any future
; Windows-on-Arm x64-emulation path; the self-contained publish above is
; win-x64 only, matching WindowsAppSDKSelfContained's own win-x64-only
; assumption elsewhere in this port (PushkarIrrigation.Maui.csproj).
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "{#MyPublishDir}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; nowait+postinstall+skipifsilent: the standard "Launch the app" checkbox
; on the final wizard page, ticked by default. The app is a GUI (WinExe)
; process, so this never opens a console window either.
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
