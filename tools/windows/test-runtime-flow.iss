; Native tests of the same state transitions, without network, registry or UAC.
[Setup]
AppName=Prerequisite policy test
AppVersion=1
CreateAppDir=no
Uninstallable=no
PrivilegesRequired=lowest
SetupArchitecture=x64
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
OutputBaseFilename=runtime-test

[Code]
var
  First, Second, Outcome, Checks, Offers, Fetches, Runs: Integer;
  Consent, DownloadOK, Repaired: Boolean;

function ProbeRuntime: Integer;
begin
  Checks := Checks + 1;
  if Checks = 1 then Result := First else Result := Second;
end;

function AcceptRuntime: Boolean;
begin
  Offers := Offers + 1;
  Result := Consent;
end;

function FetchRuntime: Boolean;
begin
  Fetches := Fetches + 1;
  Result := DownloadOK;
end;

function InstallComponent(Repair: Boolean): Integer;
begin
  Runs := Runs + 1;
  Repaired := Repair;
  Result := Outcome;
end;

#include "runtime-flow.iss"

function Scenario(BeforeCheck, AfterCheck, Code: Integer; Silent, Accept, Download,
                  Success, Retry, Restart: Boolean; Expected: String): Boolean;
var
  Failure: String;
  CanRetry: Boolean;
begin
  Checks := 0;
  Offers := 0;
  Fetches := 0;
  Runs := 0;
  First := BeforeCheck;
  Second := AfterCheck;
  Outcome := Code;
  Consent := Accept;
  DownloadOK := Download;
  Repaired := False;
  RestartPending := False;
  Failure := EnsureRuntime(Silent, CanRetry);
  Result := ((Failure = '') = Success) and (CanRetry = Retry) and
    (RestartPending = Restart) and (Repaired = ((Runs = 1) and (First = 3))) and
    (Format('%d%d%d%d', [Checks, Offers, Fetches, Runs]) = Expected);
  if Restart then begin
    Failure := EnsureRuntime(False, CanRetry);
    Result := Result and (Failure <> '') and not CanRetry and (Checks = 1);
  end;
end;

function InitializeSetup: Boolean;
begin
  Result :=
    Scenario(0,0,0, False,False,False, True,False,False,'1000') and
    Scenario(0,0,0, True,False,False, True,False,False,'1000') and
    Scenario(1,0,0, True,True,True, False,True,False,'1000') and
    Scenario(1,0,0, False,True,True, True,True,False,'2111') and
    Scenario(2,0,0, False,True,True, True,True,False,'2111') and
    Scenario(3,0,0, False,True,True, True,True,False,'2111') and
    Scenario(2,0,0, False,False,True, False,False,False,'1100') and
    Scenario(2,0,0, False,True,False, False,True,False,'1110') and
    Scenario(2,0,-2, False,True,True, False,True,False,'1111') and
    Scenario(2,0,1223, False,True,True, False,True,False,'1111') and
    Scenario(2,0,1602, False,True,True, False,True,False,'1111') and
    Scenario(2,0,1603, False,True,True, False,True,False,'1111') and
    Scenario(2,0,3010, False,True,True, False,False,True,'1111') and
    Scenario(2,0,1641, False,True,True, False,False,True,'1111') and
    Scenario(2,0,-2147021886, False,True,True, False,False,True,'1111') and
    Scenario(2,2,0, False,True,True, False,True,False,'2111') and
    Scenario(2,3,1638, False,True,True, False,True,False,'2111') and
    Scenario(2,0,1638, False,True,True, True,True,False,'2111') and
    Scenario(-1,0,0, False,True,True, False,True,False,'1000');
end;
