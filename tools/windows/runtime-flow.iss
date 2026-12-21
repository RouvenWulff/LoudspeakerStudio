{ Also compiled with controlled observations in the Windows policy test. }
var
  RestartPending: Boolean;

function EnsureRuntime(Silent: Boolean; var CanRetry: Boolean): String;
var
  Reason, Status: Integer;
begin
  CanRetry := False;
  Result := 'Restart Windows yourself, then run Setup again. Setup will not restart Windows.';
  if RestartPending then exit;
  Reason := ProbeRuntime;
  if Reason = 0 then begin
    Result := '';
    exit;
  end;
  CanRetry := True;
  Result := 'Setup could not check system requirements. Please try again.';
  if (Reason < 1) or (Reason > 3) then exit;
  Result := 'Microsoft Visual C++ v14 (x64) must be installed or repaired before continuing.';
  if Silent then exit;
  if not AcceptRuntime then begin
    CanRetry := False;
    exit;
  end;
  Result := 'The Microsoft download failed or was incomplete. Check your connection and retry.';
  if not FetchRuntime then exit;
  Status := InstallComponent(Reason = 3);
  { Burn may return an HRESULT_FROM_WIN32 instead of the original exit code. }
  if ((Status shr 16) and $FFFF) = $8007 then Status := Status and $FFFF;
  case Status of
    -2: Result := 'Setup could not verify the Microsoft signature or the x64 package. Nothing was run.';
    5, 1223: Result := 'Administrator permission was not granted for the Microsoft component.';
    1602: Result := 'Microsoft component installation was cancelled.';
    1641, 3010:
      begin
        RestartPending := True;
        CanRetry := False;
        Result := 'Microsoft requires a restart. Restart Windows yourself, then run Setup again.';
      end;
    0, 1638:
      begin
        { A concurrent install can produce 1638. Trust only a fresh check. }
        if ProbeRuntime = 0 then Result := ''
        else Result := 'The Microsoft component still needs attention. Repair it in Windows Settings or install the current x64 version.';
      end;
    else Result := 'The Microsoft component could not be installed. Close other installers and retry.';
  end;
end;
