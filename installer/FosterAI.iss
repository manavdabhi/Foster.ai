; Foster.ai Windows installer (Inno Setup 6). Build with installer\build.ps1.
; Installs per user (no admin rights), bundles its own Python 3.12 and runs
; setup.ps1 to download the pinned AI libraries, so it does not depend on
; whatever Python or PATH the computer already has.

#define AppName "Foster.ai"
#define AppVersion "2.2.1"
#define AppPublisher "Manav Dabhi"
#define AppURL "https://github.com/manavdabhi/Foster.ai"

[Setup]
AppId={{8E2C6F1A-5B7D-4C3E-9A21-F05E7A1D2B64}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
VersionInfoCompany={#AppPublisher}
VersionInfoVersion={#AppVersion}.0
AppCopyright=Copyright 2026 Foster.ai contributors
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
DefaultDirName={localappdata}\Programs\Foster.ai
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=Output
OutputBaseFilename=FosterAI-Setup
SetupIconFile=foster.ico
UninstallDisplayIcon={app}\foster.ico
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
InfoBeforeFile=..\NOTICE
CloseApplications=yes
; Python + TensorFlow + MediaPipe take about 2.5 GB once installed
ExtraDiskSpaceRequired=2700000000

[Messages]
WelcomeLabel2=This will install [name/ver] on your computer.%n%nFoster.ai opens in its own window. Setup includes its own Python and downloads about 1 GB of AI libraries (TensorFlow, MediaPipe), so keep your internet connection on. You do not need to install Python or anything else yourself.%n%nIt is recommended that you close all other applications before continuing.

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\NOTICE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\code\config.py"; DestDir: "{app}\code"; Flags: ignoreversion
Source: "..\code\webcam.py"; DestDir: "{app}\code"; Flags: ignoreversion
Source: "..\code\api\api.py"; DestDir: "{app}\code\api"; Flags: ignoreversion
Source: "..\code\web\*"; DestDir: "{app}\code\web"; Flags: ignoreversion recursesubdirs
Source: "..\code\model\*"; DestDir: "{app}\code\model"; Flags: ignoreversion
Source: "launcher.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "foster.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "setup.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "requirements-installer.txt"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "requirements-build.txt"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "cache\python-embed.zip"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "cache\get-pip.py"; DestDir: "{app}\installer"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher.py"""; WorkingDir: "{app}"; IconFilename: "{app}\foster.ico"; Comment: "Translate ASL to text and speech"; AppUserModelID: "FosterAI.Desktop"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher.py"""; WorkingDir: "{app}"; IconFilename: "{app}\foster.ico"; Comment: "Translate ASL to text and speech"; AppUserModelID: "FosterAI.Desktop"; Tasks: desktopicon

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\launcher.py"""; WorkingDir: "{app}"; Description: "Open {#AppName} now"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; Python, the downloaded libraries, the user database and logs are created after install
Type: filesandordirs; Name: "{app}"

[Code]
var
  SetupOk: Boolean;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  PowerShell, Params: String;
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := 'Setting up Python and downloading the AI libraries (about 1 GB). Follow the progress in the setup window...';
    PowerShell := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
    Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\setup.ps1') +
              '" -AppDir "' + ExpandConstant('{app}') + '"';
    SetupOk := Exec(PowerShell, Params, ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
    if not SetupOk then
      SuppressibleMsgBox('Foster.ai was copied, but setting up its AI libraries did not finish.' + #13#10#13#10 +
        'Check your internet connection and run this installer again to repair it.' + #13#10 +
        'Details: ' + ExpandConstant('{app}\install.log'), mbError, MB_OK, IDOK);
  end;
end;
