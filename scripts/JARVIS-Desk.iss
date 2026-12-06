; Inno Setup script for the JARVIS Desk Windows installer.
; Build the EXE first (scripts\build_exe.bat), then run scripts\build_installer.bat.
; Output: dist\JARVIS-Desk-Setup.exe

#define AppName "JARVIS Desk"
; build_installer.bat passes /DAppVersion from src/jarvis/version.py (the only place to change it).
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppExe "JARVIS.exe"

[Setup]
AppId={{6E1C9B2A-4F7D-4E8B-9C3A-5D2F0A7B3C91}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=JARVIS Desk contributors
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Installs for the current user without admin rights; an admin can choose "all users".
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=JARVIS-Desk-Setup
SetupIconFile=..\assets\ICON.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start JARVIS when I sign in to Windows (to hear the wake word)"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "..\dist\JARVIS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "JARVIS.Desk"
Name: "{autoprograms}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "JARVIS.Desk"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JARVIS Desk"; \
  ValueData: """{app}\{#AppExe}"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
; In-app updates run Setup silently with /UPDATE=1: reopen JARVIS when done.
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: IsInAppUpdate

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im {#AppExe}"; Flags: runhidden; RunOnceId: "StopJarvis"
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /TN ""JARVIS Desk (admin)"" /F"; Flags: runhidden; RunOnceId: "RemoveAdminTask"

[Code]
function IsInAppUpdate: Boolean;
begin
  Result := ExpandConstant('{param:UPDATE|0}') = '1';
end;

// Settings and memory live in %APPDATA%\JARVIS and API keys in Windows Credential Manager.
// Uninstall keeps them unless the user explicitly clicks Yes. A silent uninstall never deletes them
// (with /SUPPRESSMSGBOXES a plain MsgBox would auto-answer Yes).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent and DirExists(ExpandConstant('{userappdata}\JARVIS')) then
    if SuppressibleMsgBox('Also delete your JARVIS settings, memory and downloaded voice models?' + #13#10 +
              '(API keys stay in Windows Credential Manager.)', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      DelTree(ExpandConstant('{userappdata}\JARVIS'), True, True, True);
end;
