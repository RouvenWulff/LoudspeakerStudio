{ All network and elevation paths are downstream of explicit consent.
  Only the Microsoft bundle may request elevation. }
var
  Activity: TOutputMarqueeProgressWizardPage;
  Transfer: TDownloadWizardPage;

procedure ShowActivity(Text: String);
begin
  Log(Text);
  Activity.SetText(Text, '');
  Activity.Animate;
end;

function ProbeRuntime: Integer;
var
  Checker: String;
  Status: Integer;
begin
  ShowActivity('Checking system requirements...');
  Result := -1;
  Checker := ExpandConstant('{tmp}\runtime-check.exe');
  ExtractTemporaryFile('runtime-check.exe');
  if CompareText(GetSHA256OfFile(Checker), '{#CheckerHash}') <> 0 then exit;
  if Exec(Checker, '--internal-runtime-check', ExpandConstant('{tmp}'),
          SW_HIDE, ewWaitUntilTerminated, Status) then
    Result := Status;
  Log(Format('Runtime probe result %d, process status %d', [Result, Status]));
end;

function AcceptRuntime: Boolean;
begin
  Result := TaskDialogMsgBox('An additional Microsoft component is required.',
    'Setup can download and install Microsoft Visual C++ (x64) automatically.' + #13#10 +
    'Windows may ask for administrator permission for this component.',
    mbConfirmation, MB_OKCANCEL, ['Download and install', 'Cancel'], 0) = IDOK;
end;

function FetchRuntime: Boolean;
begin
  Result := False;
  Transfer.Clear;
  Transfer.Add('{#RedistUrl}', 'VC_redist.x64.exe', '{#RedistHash}');
  Transfer.Show;
  try
    try
      Transfer.Download;
      Result := True;
    except
      Log('Microsoft component download or SHA-256 verification failed: ' + GetExceptionMessage);
    end;
  finally
    Transfer.Hide;
  end;
end;

function TrustedRuntime(Name: String): Boolean;
var
  Checker, Version: String;
  Status: Integer;
begin
  Result := False;
  ShowActivity('Verifying the Microsoft component...');
  if CompareText(GetSHA256OfFile(Name), '{#RedistHash}') <> 0 then exit;
  if not GetVersionNumbersString(Name, Version) or (Version <> '14.52.37025.0') then exit;
  Checker := ExpandConstant('{tmp}\redist-check.exe');
  ExtractTemporaryFile('redist-check.exe');
  if CompareText(GetSHA256OfFile(Checker), '{#VerifierHash}') <> 0 then exit;
  Result := ExecAndLogOutput(Checker, '"' + Name + '"', ExpandConstant('{sys}'),
    SW_HIDE, ewWaitUntilTerminated, Status, nil) and (Status = 0);
  Log(Format('Microsoft signature and x64 product verification status %d', [Status]));
end;

function RunRuntime(Name: String; Repair: Boolean): Integer;
var
  Action: String;
  Status: Integer;
begin
  ShowActivity('Installing the required Microsoft component...');
  if Repair then Action := '/repair' else Action := '/install';
  { The signed bootstrapper runs asInvoker and manages its own UAC prompt. }
  if not Exec(Name, Action + ' /passive /norestart', ExpandConstant('{sys}'),
              SW_SHOWNORMAL, ewWaitUntilTerminated, Status) then begin
    Log(Format('Could not start Microsoft installer, OS error %d', [Status]));
    if (Status <> 1223) and (Status <> 5) then Status := -1;
  end;
  Log(Format('Microsoft installer %s status %d', [Action, Status]));
  Result := Status;
end;

function InstallComponent(Repair: Boolean): Integer;
var
  Name: String;
  Locked: TFileStream;
begin
  Result := -2;
  Name := ExpandConstant('{tmp}\VC_redist.x64.exe');
  if not PlainPath(Name) or not PlainPath(ExpandConstant('{tmp}')) then exit;
  { Open for reading with write and delete sharing denied. Keep this handle
    throughout verification, process creation and the child process lifetime. }
  Locked := TFileStream.Create(Name, $20);
  try
    if TrustedRuntime(Name) then Result := RunRuntime(Name, Repair);
  finally
    Locked.Free;
  end;
end;
