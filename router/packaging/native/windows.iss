#define ResourcesDir "@RESOURCES@"
#define OutputDir "@OUTPUT@"
#define ProductVersion "@VERSION@"

[Setup]
AppId=SCG.Router.Installer
AppName=Softcom AI
AppVersion={#ProductVersion}
; Old installer files must not enter a new version's retained payload.
DefaultDirName={localappdata}\Programs\SCG Router Installer\{#ProductVersion}@SUFFIX@
UsePreviousAppDir=no
; Worlds is a fresh choice each time, never remembered from an earlier run.
UsePreviousTasks=no
DefaultGroupName=Softcom AI
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=SCG-Router-Installer-{#ProductVersion}-Windows@SUFFIX@
@ARCHITECTURES@
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableStartupPrompt=yes
SetupIconFile=@ICON@
; Microsoft's licence requires users to accept terms protecting its runtime files.
LicenseFile=@TERMS@
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableFinishedPage=yes
Uninstallable=no

[Tasks]
Name: worlds; Description: "Install Worlds, to see and direct Codex and Claude agents from your phone (about 200 MB, stays off until you turn it on)"; GroupDescription: "Optional extras. You can add or remove these later in Services."; Flags: unchecked

[Files]
; Keep the probe in front of the solid-compressed runtime.
Source: "@REPEAT_PROBE@"; Flags: dontcopy
Source: "@REPEAT_INVENTORY@"; Flags: dontcopy
Source: "@REPEAT_ICON@"; Flags: dontcopy
Source: "{#ResourcesDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; Earlier names of the group and shortcut below.
Type: files; Name: "{userprograms}\SCG Router\Install SCG Router.lnk"
Type: dirifempty; Name: "{userprograms}\SCG Router"
Type: files; Name: "{userprograms}\Softcom Router\Install Softcom Router.lnk"
Type: dirifempty; Name: "{userprograms}\Softcom Router"

[Icons]
Name: "{group}\Install Softcom AI"; Filename: "{app}\runtime\python\pythonw.exe"; Parameters: """{app}\router\packaging\native_setup.py"" --resources ""{app}"" --action install"

[Run]
Filename: "{app}\runtime\python\pythonw.exe"; Parameters: """{app}\router\packaging\native_setup.py"" --resources ""{app}"" --action install"; Description: "Set up Softcom AI"; Flags: postinstall skipifsilent; Tasks: not worlds
Filename: "{app}\runtime\python\pythonw.exe"; Parameters: """{app}\router\packaging\native_setup.py"" --resources ""{app}"" --action install --worlds add"; Description: "Set up Softcom AI"; Flags: postinstall skipifsilent; Tasks: worlds

[Code]
function SetEnvironmentVariable(lpName, lpValue: String): Boolean;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall';

function InitializeSetup: Boolean;
var
  Code: Integer;
  Folder, PreviousExtract: String;
begin
  Result := True;
  if WizardSilent or (ParamCount > 0) then
    Exit;
  try
    ExtractTemporaryFile('repeat-menu.exe');
    ExtractTemporaryFile('repeat-files.txt');
    ExtractTemporaryFile('repeat-icon.png');
    Folder := ExpandConstant('{tmp}');
    PreviousExtract := GetEnv('DOTNET_BUNDLE_EXTRACT_BASE_DIR');
    if not SetEnvironmentVariable('DOTNET_BUNDLE_EXTRACT_BASE_DIR', Folder) then
      Exit;
    try
      if Exec(Folder + '\repeat-menu.exe', '--repeat "' + Folder + '\repeat-files.txt" "' +
        Folder + '\repeat-icon.png"', Folder, SW_SHOWNORMAL, ewWaitUntilTerminated, Code) then
        Result := Code <> 0;
    finally
      SetEnvironmentVariable('DOTNET_BUNDLE_EXTRACT_BASE_DIR', PreviousExtract);
    end;
  except
    Log('Softcom AI repeat check was unavailable.');
  end;
end;

procedure InitializeWizard;
begin
  WizardForm.Caption := 'Softcom AI';
end;
