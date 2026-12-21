; Inno Setup 7. The builder supplies Display, Numeric and Inventory.
#define Product "LoudspeakerStudio"
#define Base "{app}\versions\{code:Slot}"
#define Launcher Base + "\LoudspeakerStudio.exe"
#define Capabilities "Software\LoudspeakerStudio.Windows.x64\Capabilities"

[Setup]
AppId=LoudspeakerStudio.Windows.x64
AppName={#Product}
AppPublisher=RouvenWulff
AppPublisherURL=https://github.com/RouvenWulff/LoudspeakerStudio
AppVersion={#Display}
VersionInfoVersion={#Numeric}
VersionInfoCompany=RouvenWulff
DefaultDirName={localappdata}\Programs\LoudspeakerStudio
UsePreviousAppDir=no
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
SetupArchitecture=x64
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.17763
SetupIconFile=app.ico
UninstallDisplayIcon={#Launcher}
UninstallLogMode=append
ChangesAssociations=yes
AppMutex=Global\LoudspeakerStudio.Running
SetupMutex=Global\LoudspeakerStudio.Setup
CloseApplications=no
RestartApplications=no
WizardStyle=modern dynamic
WizardBackColorDynamicDark=#1C242E
WizardSizePercent=117,100
WizardKeepAspectRatio=yes
WizardImageFile=
WizardSmallImageFile=
WizardImageFileDynamicDark=
WizardSmallImageFileDynamicDark=
DisableWelcomePage=yes
Compression=lzma2
SolidCompression=yes

[Messages]
SetupWindowTitle=%1 Setup
WizardReady=Installation options
ReadyLabel1=Install [name] for your Windows account.
WizardPreparing=Preparing installation
PreparingDesc=Setup is checking your installation.
WizardInstalling=Installing LoudspeakerStudio
InstallingLabel=Please wait while Setup installs [name].
FinishedHeadingLabel=Installation complete
FinishedLabel=[name] has been installed for your Windows account.
FinishedLabelNoIcons=[name] has been installed for your Windows account.

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "banner.bmp"; Flags: dontcopy
Source: "LoudspeakerStudio\*"; DestDir: "{#Base}"; Flags: ignoreversion recursesubdirs uninsneveruninstall
Source: "payload.sha256"; DestDir: "{#Base}"; Flags: ignoreversion uninsneveruninstall; AfterInstall: VerifyPayload

[Icons]
Name: "{userprograms}\LoudspeakerStudio"; Filename: "{#Launcher}"; WorkingDir: "{#Base}"; Flags: uninsneveruninstall; BeforeInstall: RequireVerified
Name: "{userdesktop}\LoudspeakerStudio"; Filename: "{#Launcher}"; WorkingDir: "{#Base}"; Tasks: desktopicon; Flags: uninsneveruninstall; BeforeInstall: RequireVerified

[Registry]
Root: HKCU; Subkey: "Software\LoudspeakerStudio.Windows.x64"; ValueType: string; ValueName: "Slot"; ValueData: "{code:Slot}"; BeforeInstall: RequireVerified
Root: HKCU; Subkey: "{#Capabilities}"; ValueType: string; ValueName: "ApplicationName"; ValueData: "LoudspeakerStudio"
Root: HKCU; Subkey: "{#Capabilities}"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Loudspeaker design and simulation"
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "LoudspeakerStudio"; ValueData: "{#Capabilities}"
#sub Document
Root: HKCU; Subkey: "Software\Classes\LoudspeakerStudio.{#Kind}"; ValueType: string; ValueData: "LoudspeakerStudio {#Label}"
Root: HKCU; Subkey: "Software\Classes\LoudspeakerStudio.{#Kind}\DefaultIcon"; ValueType: string; ValueData: """{#Base}\FileIcons\{#Icon}.ico"",0"
Root: HKCU; Subkey: "Software\Classes\LoudspeakerStudio.{#Kind}\shell\open\command"; ValueType: string; ValueData: """{#Launcher}"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\.{#Ext}\OpenWithProgids"; ValueType: string; ValueName: "LoudspeakerStudio.{#Kind}"; ValueData: ""
Root: HKCU; Subkey: "{#Capabilities}\FileAssociations"; ValueType: string; ValueName: ".{#Ext}"; ValueData: "LoudspeakerStudio.{#Kind}"
#endsub
#define Kind "Project"
#define Label "Project"
#define Icon "LSS"
#define Ext "lss"
#expr Document
#define Kind "Driver"
#define Label "Driver"
#define Icon "LSSD"
#define Ext "lssd"
#expr Document
#define Kind "Library"
#define Label "Driver Library"
#define Icon "LSSL"
#define Ext "lssl"
#expr Document

[Run]
Filename: "{#Launcher}"; WorkingDir: "{#Base}"; Description: "Launch LoudspeakerStudio"; Flags: postinstall nowait skipifsilent; Check: LaunchAfterInstall

[Code]
var
  Current, Previous, PreviousHash: String;
  Guard: THandle;
  Verified: Boolean;

function OpenGuard(Attributes: THandle; Owned: BOOL; Name: String): THandle;
  external 'CreateMutexW@kernel32.dll stdcall';
function ReleaseGuard(Handle: THandle): BOOL;
  external 'CloseHandle@kernel32.dll stdcall';
function AttributesOf(Name: String): DWORD;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function BeginMaintenance: Boolean;
begin
  if Guard = 0 then begin
    Guard := OpenGuard(0, False, 'Global\LoudspeakerStudio.Maintenance');
    { ERROR_ALREADY_EXISTS means another setup or uninstaller owns the guard. }
    if (DLLGetLastError = 183) and (Guard <> 0) then begin
      ReleaseGuard(Guard);
      Guard := 0;
    end;
  end;
  Result := (Guard <> 0) and not CheckForMutexes('Global\LoudspeakerStudio.Running');
end;

function Slot(Param: String): String;
begin
  Result := Current;
end;

function Folder(Id: String): String;
begin
  Result := ExpandConstant('{app}\versions\') + Id;
end;

function ValidSlot(Id: String): Boolean;
begin
  Result := (StrToIntDef(Id, 0) > 0) and (IntToStr(StrToIntDef(Id, 0)) = Id);
end;

function PlainPath(Name: String): Boolean;
var Attr: DWORD;
begin
  Attr := AttributesOf(Name);
  Result := (Attr <> $FFFFFFFF) and ((Attr and $400) = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  OldVersion, NewVersion: Int64;
  Old: String;
  N: Integer;
begin
  Result := 'Close all LoudspeakerStudio windows and finish any other setup or removal before retrying.';
  if not BeginMaintenance then exit;
  Result := 'Install in the default personal Programs folder.';
  if CompareText(ExpandConstant('{app}'), ExpandConstant('{localappdata}\Programs\LoudspeakerStudio')) <> 0 then exit;
  if DirExists(ExpandConstant('{app}')) and not PlainPath(ExpandConstant('{app}')) then exit;
  if DirExists(ExpandConstant('{app}\versions')) and not PlainPath(ExpandConstant('{app}\versions')) then exit;
  Previous := GetPreviousData('PayloadSlot', '');
  PreviousHash := GetPreviousData('PayloadHash', '');
  Old := GetPreviousData('NumericVersion', '');
  Result := 'A newer or unrecognized version is installed. Use a current full installer.';
  if Old <> '' then begin
    if not StrToVersion(Old, OldVersion) or not StrToVersion('{#Numeric}', NewVersion) then exit;
    if ComparePackedVersion(OldVersion, NewVersion) > 0 then exit;
  end;
  N := 1;
  repeat
    Current := IntToStr(N);
    N := N + 1;
  until not DirExists(Folder(Current)) and not FileExists(Folder(Current)) and (Current <> Previous);
  Result := '';
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'PayloadSlot', Current);
  SetPreviousData(PreviousDataKey, 'PayloadHash', '{#Inventory}');
  SetPreviousData(PreviousDataKey, 'NumericVersion', '{#Numeric}');
end;

{ Only a known manifest may authorize deletion. Never follow a junction, glob
  a directory, or remove a changed file. Directories must already be empty. }
function ProcessPayload(Id, Expected: String; Remove: Boolean): Boolean;
var
  Root, Manifest, Line, Rel, Name, Parent: String;
  Rows: TArrayOfString;
  I: Integer;
  Safe: Boolean;
begin
  Result := False;
  if not ValidSlot(Id) or (Length(Expected) <> 64) then exit;
  Root := Folder(Id);
  Manifest := Root + '\payload.sha256';
  if not PlainPath(ExpandConstant('{app}')) or not PlainPath(ExtractFileDir(Root)) or
     not PlainPath(Root) or not PlainPath(Manifest) then exit;
  if CompareText(GetSHA256OfFile(Manifest), Expected) <> 0 then exit;
  if not LoadStringsFromFile(Manifest, Rows) or (GetArrayLength(Rows) = 0) then exit;
  for I := 0 to GetArrayLength(Rows) - 1 do begin
    Line := Rows[I];
    Rel := Copy(Line, 67, Length(Line));
    if (Rel = '') or (Copy(Rel, 1, 1) = '/') or (Pos('\', Rel) > 0) or
       (Pos(':', Rel) > 0) or (Pos('/../', '/' + Rel + '/') > 0) then exit;
    StringChangeEx(Rel, '/', '\', True);
    Name := Root + '\' + Rel;
    Parent := ExtractFileDir(Name);
    Safe := PlainPath(Name);
    while Safe and (Length(Parent) > Length(Root)) do begin
      Safe := PlainPath(Parent);
      Parent := ExtractFileDir(Parent);
    end;
    if Safe then Safe := CompareText(GetSHA256OfFile(Name), Copy(Line, 1, 64)) = 0;
    if not Remove and not Safe then exit;
    if Remove and Safe then begin
      if not DeleteFile(Name) then continue;
      Parent := ExtractFileDir(Name);
      while Length(Parent) > Length(Root) do begin
        if not RemoveDir(Parent) then break;
        Parent := ExtractFileDir(Parent);
      end;
    end;
  end;
  if Remove then begin
    DeleteFile(Manifest);
    RemoveDir(Root);
  end;
  Result := True;
end;

procedure VerifyPayload;
var Status: Integer;
begin
  if not ProcessPayload(Current, '{#Inventory}', False) then
    RaiseException('The installed files failed verification. Please retry setup.');
  if not Exec(ExpandConstant('{#Launcher}'), '--internal-setup-check', Folder(Current),
              SW_SHOWNORMAL, ewWaitUntilTerminated, Status) or (Status <> 0) then
    RaiseException('Startup check failed. Check the Microsoft Visual C++ x64 runtime and retry.');
  Verified := True;
end;

procedure RequireVerified;
begin
  if not Verified then RaiseException('The full installation is required.');
end;

procedure Retire(Id, Expected: String);
begin
  try
    if not ProcessPayload(Id, Expected, True) then Log('Kept unverified directory.');
  except
    Log('Kept inaccessible files: ' + GetExceptionMessage);
  end;
end;

procedure RemoveShortcut(Where, Id: String);
var
  Name: String;
  Shell, Link: Variant;
begin
  Name := ExpandConstant(Where) + '\LoudspeakerStudio.lnk';
  if not ValidSlot(Id) or not PlainPath(Name) then exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    Link := Shell.CreateShortcut(Name);
    if CompareText(Link.TargetPath, Folder(Id) + '\LoudspeakerStudio.exe') = 0 then
      DeleteFile(Name);
  except
    Log('Kept unverified shortcut: ' + GetExceptionMessage);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then begin
    if Verified and (Previous <> '') and (Previous <> Current) then begin
      if not WizardIsTaskSelected('desktopicon') then
        RemoveShortcut('{userdesktop}', Previous);
      Retire(Previous, PreviousHash);
    end;
    ReleaseGuard(Guard);
    Guard := 0;
  end;
end;

function InitializeUninstall: Boolean;
begin
  Result := BeginMaintenance;
  if not Result then MsgBox('Close LoudspeakerStudio before uninstalling.', mbError, MB_OK);
end;

procedure RemoveValue(Key, Name, Expected: String);
var Value: String;
begin
  if RegQueryStringValue(HKCU, Key, Name, Value) and (Value = Expected) then begin
    RegDeleteValue(HKCU, Key, Name);
    RegDeleteKeyIfEmpty(HKCU, Key);
  end;
end;

procedure RemoveDocument(Ext, Kind, Caption, Icon: String);
var Prog, Key, Exe, Command: String;
begin
  Prog := 'LoudspeakerStudio.' + Kind;
  Key := 'Software\Classes\' + Prog;
  Exe := '"' + Folder(Current) + '\LoudspeakerStudio.exe" "%1"';
  if not RegQueryStringValue(HKCU, Key + '\shell\open\command', '', Command) or (Command <> Exe) then exit;
  RemoveValue('{#Capabilities}\FileAssociations', '.' + Ext, Prog);
  RemoveValue('Software\Classes\.' + Ext + '\OpenWithProgids', Prog, '');
  RemoveValue(Key + '\shell\open\command', '', Exe);
  RegDeleteKeyIfEmpty(HKCU, Key + '\shell\open');
  RegDeleteKeyIfEmpty(HKCU, Key + '\shell');
  RemoveValue(Key + '\DefaultIcon', '', '"' + Folder(Current) + '\FileIcons\' + Icon + '.ico",0');
  RemoveValue(Key, '', 'LoudspeakerStudio ' + Caption);
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usUninstall then begin
    if not RegQueryStringValue(HKCU, 'Software\LoudspeakerStudio.Windows.x64', 'Slot', Current)
       or not ValidSlot(Current) then exit;
    RemoveDocument('lss', 'Project', 'Project', 'LSS');
    RemoveDocument('lssd', 'Driver', 'Driver', 'LSSD');
    RemoveDocument('lssl', 'Library', 'Driver Library', 'LSSL');
    RemoveValue('{#Capabilities}', 'ApplicationName', 'LoudspeakerStudio');
    RemoveValue('{#Capabilities}', 'ApplicationDescription', 'Loudspeaker design and simulation');
    RemoveValue('Software\LoudspeakerStudio.Windows.x64', 'Slot', Current);
    RemoveValue('Software\RegisteredApplications', 'LoudspeakerStudio', '{#Capabilities}');
    RemoveShortcut('{userprograms}', Current);
    RemoveShortcut('{userdesktop}', Current);
    Retire(Current, '{#Inventory}');
    RemoveDir(ExpandConstant('{app}\versions'));
  end;
end;

#include "wizard.iss"
