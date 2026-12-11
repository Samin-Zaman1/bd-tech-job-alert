; The Windows installer (Inno Setup 6 or 7). Built by build.ps1, which passes AppVersion and SourceDir.
; Installs for the current user only (no administrator rights needed). Your data lives in
; %LOCALAPPDATA%\BD Tech Job Alert and is kept when the app is uninstalled.

#define AppName "BD Tech Job Alert"
#define AppExe "BD Tech Job Alert.exe"

[Setup]
AppId={{8D4B922D-9C14-4D4B-96E3-4954BAA57D43}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=BD Tech Job Alert
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=BD-Tech-Job-Alert-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=yes

[Tasks]
Name: "schedule"; Description: "Check for new jobs in the background at 9 AM and 9 PM"
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "schedule install"; Flags: runhidden; Tasks: schedule; StatusMsg: "Scheduling the background checks..."
Filename: "{app}\{#AppExe}"; Description: "Open {#AppName}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{app}\{#AppExe}"; Parameters: "schedule remove"; Flags: runhidden; RunOnceId: "RemoveSchedule"
