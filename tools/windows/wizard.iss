{ The Ready page keeps Inno's default Install button and validation sequence. }
var
  Destination: TNewEdit;
  DesktopCheck, LaunchCheck: TNewCheckBox;
  Upgrading: Boolean;

function IsUpgrade: Boolean;
var
  Old: String;
  OldVersion, NewVersion: Int64;
begin
  Result := False;
  Old := GetPreviousData('NumericVersion', '');
  { No previous registration is a fresh install, never a zero-version upgrade. }
  if Old = '' then exit;
  if not StrToVersion(Old, OldVersion) then exit;
  if not StrToVersion('{#Numeric}', NewVersion) then exit;
  Result := ComparePackedVersion(OldVersion, NewVersion) < 0;
end;

procedure CreateBanner;
var
  Banner: TBitmapImage;
  H: Integer;
begin
  ExtractTemporaryFile('banner.bmp');
  Banner := TBitmapImage.Create(WizardForm);
  Banner.Parent := WizardForm;
  Banner.Bitmap.LoadFromFile(ExpandConstant('{tmp}\banner.bmp'));
  { Render at source resolution before Inno scales the combined header. }
  with Banner.Bitmap.Canvas do begin
    Brush.Style := bsClear;
    Font.Name := 'Segoe UI';
    Font.Color := $E8DFD7;
    Font.Height := -48;
    TextOut(86, 172, 'Loudspeaker Engineering Software');
    Font.Height := -41;
    TextOut(88, 253, '{#Display}');
  end;
  Banner.Stretch := True;
  H := WizardForm.ClientWidth * Banner.Bitmap.Height div Banner.Bitmap.Width;
  Banner.SetBounds(0, 0, WizardForm.ClientWidth, H);
  WizardForm.IncTopDecHeight(WizardForm.OuterNotebook, H);
end;

procedure LayoutPages;
var
  Margin, W, X, Y, H: Integer;
begin
  with WizardForm do begin
    WizardSmallBitmapImage.Visible := False;
    WizardBitmapImage2.Visible := False;
    Margin := ScaleX(24);
    W := ClientWidth - 2 * Margin;
    MainPanel.Height := ScaleY(60);
    PageNameLabel.Font.Height := -ScaleY(19);
    PageNameLabel.SetBounds(Margin, ScaleY(7), W, ScaleY(26));
    PageDescriptionLabel.Font.Height := -ScaleY(12);
    PageDescriptionLabel.SetBounds(Margin, ScaleY(35), W, ScaleY(23));
    InnerNotebook.SetBounds(Margin, MainPanel.Height, W,
      OuterNotebook.Height - MainPanel.Height - ScaleY(4));

    FinishedHeadingLabel.Font.Height := PageNameLabel.Font.Height;
    FinishedHeadingLabel.SetBounds(Margin, PageNameLabel.Top, W, PageNameLabel.Height);
    FinishedLabel.SetBounds(Margin, PageDescriptionLabel.Top, W, ScaleY(54));
    { Inno repositions the restart choices when it sets the final text. }
    YesRadio.Left := Margin;
    YesRadio.Width := W;
    NoRadio.Left := Margin;
    NoRadio.Width := W;

    X := ClientWidth - ScaleX(12);
    H := ScaleY(28);
    Y := Bevel.Top + (ClientHeight - Bevel.Top - H) div 2;
    CancelButton.SetBounds(X - ScaleX(87), Y, ScaleX(87), H);
    NextButton.SetBounds(CancelButton.Left - ScaleX(104), Y, ScaleX(96), H);
    NextButton.Font.Style := [fsBold];
    BackButton.SetBounds(NextButton.Left - ScaleX(95), Y, ScaleX(87), H);
  end;
end;

function OptionCheck(Y: Integer; Title: String): TNewCheckBox;
begin
  Result := TNewCheckBox.Create(WizardForm);
  Result.Parent := WizardForm.ReadyPage;
  Result.SetBounds(0, ScaleY(Y), WizardForm.InnerNotebook.Width, ScaleY(21));
  Result.Font.Height := -ScaleY(12);
  Result.Caption := Title;
  Result.TabStop := True;
end;

procedure InitializeWizard;
var
  Prompt: TNewStaticText;
begin
  Upgrading := IsUpgrade;
  CreateBanner;
  LayoutPages;
  Activity := CreateOutputMarqueeProgressPage('Installing LoudspeakerStudio',
    'Please wait while Setup prepares your installation.');
  Transfer := CreateDownloadPage('Downloading required Microsoft components',
    'Setup will verify the download before running it.', nil);
  Transfer.ShowBaseNameInsteadOfUrl := True;

  Prompt := TNewStaticText.Create(WizardForm);
  Prompt.Parent := WizardForm.ReadyPage;
  Prompt.AutoSize := False;
  Prompt.SetBounds(0, ScaleY(4), WizardForm.InnerNotebook.Width, ScaleY(19));
  Prompt.Font.Style := [fsBold];
  Prompt.Caption := 'Destination &folder';
  Destination := TNewEdit.Create(WizardForm);
  Destination.Parent := WizardForm.ReadyPage;
  Destination.Font.Height := -ScaleY(12);
  Destination.SetBounds(0, ScaleY(26), WizardForm.InnerNotebook.Width, ScaleY(25));
  Destination.ReadOnly := True;
  Destination.TabStop := True;
  Prompt.FocusControl := Destination;

  DesktopCheck := OptionCheck(63, 'Create a &desktop shortcut');
  LaunchCheck := OptionCheck(88, '&Launch LoudspeakerStudio after installation');
  LaunchCheck.Checked := True;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := PageID = wpSelectTasks;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  { Silent runs keep Inno's own /TASKS, /MERGETASKS and previous selections. }
  if (CurPageID = wpReady) and not WizardSilent then begin
    if DesktopCheck.Checked then
      WizardSelectTasks('desktopicon')
    else
      WizardSelectTasks('!desktopicon');
  end;
  Result := True;
end;

function LaunchAfterInstall: Boolean;
begin
  Result := Verified and Activated and not WizardSilent and LaunchCheck.Checked;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  with WizardForm do begin
    if CurPageID = wpReady then begin
      ReadyLabel.Visible := False;
      ReadyMemo.Visible := False;
      Destination.Text := WizardDirValue;
      DesktopCheck.Checked := WizardIsTaskSelected('desktopicon');
      if Upgrading then begin
        PageNameLabel.Caption := 'Upgrade options';
        PageDescriptionLabel.Caption := 'Upgrade LoudspeakerStudio for your Windows account.';
      end;
    end else if (CurPageID = wpInstalling) and Upgrading then begin
      PageNameLabel.Caption := 'Upgrading LoudspeakerStudio';
      PageDescriptionLabel.Caption := 'Please wait while Setup upgrades your installation.';
    end else if CurPageID = wpFinished then begin
      { Keep the engine's postinstall entry and its restart suppression.
        The choice was already made on the options page. }
      RunList.Visible := False;
      NextButton.Left := CancelButton.Left + CancelButton.Width - NextButton.Width;
      if not YesRadio.Visible then begin
        if Upgrading then FinishedHeadingLabel.Caption := 'Upgrade complete';
        if RunList.Items.Count > 0 then
          FinishedLabel.Caption := 'Select Finish to launch LoudspeakerStudio.';
        if not WizardSilent then ActiveControl := NextButton;
      end;
    end;
  end;
end;
