# Disposable Windows builder only. Never run against a personal profile.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:LSS_RUNNER_KIND -ne 'github-hosted') {
    # A separate, explicitly enrolled disposable VM is required. Reject
    # personal profiles even if environment variables were misconfigured.
    $profileRoot = 'C:\Users\LSSReleaseTest'
    $account = [Security.Principal.WindowsIdentity]::GetCurrent()
    if ($env:LSS_DISPOSABLE_PROFILE -ne '1' -or
        $env:LSS_DISPOSABLE_VM -ne 'installer-lifecycle' -or
        $account.Name -ne "$env:COMPUTERNAME\LSSReleaseTest" -or
        [Environment]::GetFolderPath('UserProfile') -ne $profileRoot -or
        [Environment]::GetFolderPath('LocalApplicationData') -ne "$profileRoot\AppData\Local" -or
        $env:LOCALAPPDATA -ne "$profileRoot\AppData\Local" -or
        [Environment]::GetFolderPath('DesktopDirectory') -ne "$profileRoot\Desktop" -or
        [Environment]::GetFolderPath('Programs') -ne "$profileRoot\AppData\Roaming\Microsoft\Windows\Start Menu\Programs" -or
        (Test-Path "$env:LOCALAPPDATA\LoudspeakerStudio") -or
        (Test-Path 'HKCU:\Software\LoudspeakerStudio') -or
        (Get-Process -Name LoudspeakerStudio -ErrorAction SilentlyContinue)) {
        throw 'A clean disposable hosted runner or isolated release VM is required'
    }
}
$base = Join-Path $env:LOCALAPPDATA 'Programs\LoudspeakerStudio'
$state = 'HKCU:\Software\LoudspeakerStudio.Windows.x64'
$classes = 'HKCU:\Software\Classes'
$uninstall = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\LoudspeakerStudio.Windows.x64_is1'
$start = Join-Path ([Environment]::GetFolderPath('Programs')) 'LoudspeakerStudio.lnk'
$desktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'LoudspeakerStudio.lnk'
$types = @{lss='Project'; lssd='Driver'; lssl='Library'}
foreach ($path in @($base, $state, $uninstall, $start, $desktop)) {
    if (Test-Path -LiteralPath $path) { throw "Non-empty test profile at $path" }
}
foreach ($kind in $types.Values) {
    if (Test-Path "$classes\LoudspeakerStudio.$kind") { throw 'Existing file handler' }
}
$setup = (Get-Item dist/alpha/*-Setup.exe).FullName
if ((Get-FileHash $setup).Hash -ne (Get-Content "$setup.sha256").Split(' ')[0]) {
    throw 'Installer checksum mismatch'
}
function Invoke-VerifiedSetup([string]$File, [string[]]$Options) {
    $proc = Start-Process -FilePath $File -ArgumentList $Options -Wait -PassThru
    if ($proc.ExitCode -ne 0) { throw "Setup failed with exit code $($proc.ExitCode)" }
}
function Test-Installation {
    python -m tools.release.installed_check @args
    if ($LASTEXITCODE -ne 0) { throw "Installation check failed ($args)" }
}
function Assert-SetupBlocked {
    $slot = Get-ItemPropertyValue $state Slot
    $proc = Start-Process -FilePath $setup -ArgumentList $flags -PassThru
    if (!$proc.WaitForExit(90000) -or $proc.ExitCode -eq 0 -or
        $slot -ne (Get-ItemPropertyValue $state Slot)) { throw 'Unsafe replacement' }
    Write-Host "Setup blocked, unchanged slot $slot, exit code $($proc.ExitCode)"
}
function Assert-FailedStartup {
    # Force the real Qt probe to reject the offscreen platform. Do not mask
    # launcher dialogs via the build flag on this path.
    $log = Join-Path $env:RUNNER_TEMP 'startup-failure.log'
    $previous = $env:QT_QPA_PLATFORM
    $buildFlag = $env:LSS_BUILD_TEST
    try {
        $env:QT_QPA_PLATFORM = 'offscreen'
        $env:LSS_BUILD_TEST = $null
        $proc = Start-Process $setup -ArgumentList ($flags + ('/LOG="' + $log + '"')) -PassThru
        if (!$proc.WaitForExit(120000) -or $proc.ExitCode -ne 7) {
            throw "Startup failure did not block installation: $($proc.ExitCode)"
        }
        $text = Get-Content -Raw -LiteralPath $log
        if ($text -notmatch 'Startup verification failed, status 1\b' -or
            $text -match 'Expression error|Internal error|Installation process succeeded') {
            throw 'Unexpected failure state or launcher dialog'
        }
        Write-Host 'Real startup probe failure blocked activation, exit 7'
    } finally {
        $env:QT_QPA_PLATFORM = $previous
        $env:LSS_BUILD_TEST = $buildFlag
    }
}
function Test-Document([string]$Extension) {
    $file = Get-Item "$fixtures\*.$Extension"
    $launch = [Diagnostics.ProcessStartInfo]::new($exe)
    $launch.UseShellExecute = $false
    $launch.ArgumentList.Add($file.FullName)
    $outer = [Diagnostics.Process]::Start($launch)
    $limit = [DateTime]::UtcNow.AddSeconds(90)
    $prompt = @{lssd='Import Driver'; lssl='Import Library'}[$Extension]
    do {
        Start-Sleep -Milliseconds 250
        if ($outer.HasExited -or [DateTime]::UtcNow -gt $limit) {
            throw "No expected application window for $Extension"
        }
        $gui = Get-Process -Name LoudspeakerStudio -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -eq "$next\app\LoudspeakerStudio.exe" }
        if (!$gui) { continue }
        if ($prompt) {
            Test-Installation dismiss $prompt $gui.Id
            $prompt = $null
            continue
        }
        if ($gui.MainWindowTitle -notlike '*LoudspeakerStudio*') { continue }
        if ($Extension -eq 'lss') {
            if (!$gui.MainWindowTitle.Contains($file.Name)) { continue }
            Assert-SetupBlocked
        }
        if ($gui.CloseMainWindow()) { break }
    } while ($true)
    if (!$outer.WaitForExit(30000) -or $outer.ExitCode -ne 0) {
        throw "Failed to close $Extension"
    }
    Write-Host "Opened $Extension from Unicode path, closed cleanly"
}
$flags = @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART')
$fixtures = Join-Path $env:RUNNER_TEMP 'Projekte Ü'
Test-Installation seed $fixtures
$foreign = "$classes\.lss\OpenWithProgids"
if (!(Test-Path $foreign)) { New-Item $foreign -Force | Out-Null }
New-ItemProperty $foreign -Name 'Example.Other' -Value '' | Out-Null
Assert-FailedStartup
foreach ($path in @($state, $uninstall, $start, $desktop)) {
    if (Test-Path -LiteralPath $path) { throw "Activated failed installation at $path" }
}
Invoke-VerifiedSetup $setup $flags
$first = Join-Path "$base\versions" (Get-ItemPropertyValue $state Slot)
if (!(Test-Path $start) -or (Test-Path $desktop)) { throw 'Unexpected shortcuts' }
Test-Installation installed $first
if ($env:GITHUB_EVENT_NAME -eq 'workflow_dispatch') {
    python -m tools.release.startup_probe (Join-Path $first 'LoudspeakerStudio.exe') build/wizard installed
    if ($LASTEXITCODE -ne 0) { throw 'Installed startup observation failed' }
}
$numeric = 'Inno Setup CodeFile: NumericVersion'
$current = Get-ItemPropertyValue $uninstall $numeric
$display = (Get-Content -Raw dist/alpha/build.json | ConvertFrom-Json).version
if ((Get-ItemPropertyValue $uninstall Publisher) -ne 'RouvenWulff' -or
    (Get-ItemPropertyValue $uninstall DisplayVersion) -ne $display.Replace('a',' Alpha ') -or
    $current -ne $display.Replace('a','.')) { throw 'Unexpected Apps entry' }
Write-Host "Fresh per-user install at $first, Apps registration and default shortcuts verified"
$kept = Join-Path $first 'User project.lss'
Set-Content -LiteralPath $kept -Value 'User content'
$priorSlot = Get-ItemPropertyValue $state Slot
$oldShortcut = (Get-FileHash $start).Hash
Assert-FailedStartup
if ((Get-ItemPropertyValue $state Slot) -ne $priorSlot -or
    (Get-ItemPropertyValue $uninstall $numeric) -ne $current -or
    (Get-FileHash $start).Hash -ne $oldShortcut -or
    (Get-Content $kept) -ne 'User content') { throw 'Failed upgrade changed live installation' }
Test-Installation check $fixtures
Set-ItemProperty $uninstall -Name $numeric -Value '1.0.0.0'
Assert-SetupBlocked
Set-ItemProperty $uninstall -Name $numeric -Value '0.0.0.1'
Invoke-VerifiedSetup $setup $flags
$upgraded = Join-Path "$base\versions" (Get-ItemPropertyValue $state Slot)
if ($first -eq $upgraded -or (Test-Path "$first\LoudspeakerStudio.exe") -or
    (Get-ItemPropertyValue $uninstall $numeric) -ne $current -or
    (Get-Content $kept) -ne 'User content') { throw 'Upgrade failed' }
Test-Installation check $fixtures
Test-Installation installed $upgraded
Write-Host 'Older and newer version metadata fixtures verified'
# A missing file should be restored by a full same-version reinstall.
Remove-Item -LiteralPath "$upgraded\FileIcons\LSS.ico"
Invoke-VerifiedSetup $setup ($flags + '/TASKS=desktopicon')
$next = Join-Path "$base\versions" (Get-ItemPropertyValue $state Slot)
$exe = Join-Path $next 'LoudspeakerStudio.exe'
if ($upgraded -eq $next -or (Test-Path "$upgraded\LoudspeakerStudio.exe") -or !(Test-Path $exe)) {
    throw 'Full replacement failed'
}
Test-Installation installed $next
Test-Installation check $fixtures
$unrelated = Join-Path $next 'Other.txt'
Set-Content -LiteralPath $unrelated -Value 'Keep'
$registered = 'HKCU:\Software\RegisteredApplications'
if ((Get-ItemPropertyValue $registered LoudspeakerStudio) -ne
    'Software\LoudspeakerStudio.Windows.x64\Capabilities') { throw 'Missing capabilities' }
$shell = New-Object -ComObject WScript.Shell
foreach ($link in @($start,$desktop)) {
    if ($shell.CreateShortcut($link).TargetPath -ne $exe) { throw "Wrong target $link" }
}
foreach ($ext in $types.Keys) {
    $prog = 'LoudspeakerStudio.' + $types[$ext]
    $key = "$classes\$prog"
    $cmd = (Get-Item "$key\shell\open\command").GetValue('')
    $icon = (Get-Item "$key\DefaultIcon").GetValue('')
    if ($cmd -ne ('"' + $exe + '" "%1"') -or
        $icon -ne ('"' + $next + '\FileIcons\' + $ext + '.ico",0') -or
        $prog -notin (Get-Item "$classes\.$ext\OpenWithProgids").Property -or
        (Get-ItemPropertyValue "$state\Capabilities\FileAssociations" ".$ext") -ne $prog) {
        throw "Shell registration mismatch for $ext"
    }
    Test-Document $ext
}
Write-Host 'Reinstallation, repair, shortcut targets and all three file handlers verified'
$remove = (Get-ItemPropertyValue $uninstall UninstallString).Trim('"')
if ($remove -ne "$base\unins000.exe") { throw 'Unexpected uninstaller' }
Invoke-VerifiedSetup $remove $flags
foreach ($path in @($start,$desktop,$exe,$uninstall,$state)) {
    if (Test-Path $path) { throw "Installation left behind $path" }
}
foreach ($ext in $types.Keys) {
    $prog = 'LoudspeakerStudio.' + $types[$ext]
    $open = "$classes\.$ext\OpenWithProgids"
    if ((Test-Path "$classes\$prog") -or
        ((Test-Path $open) -and $prog -in (Get-Item $open).Property)) {
        throw 'Handler left behind'
    }
}
if ('LoudspeakerStudio' -in (Get-Item $registered).Property -or
    (Get-Content $unrelated) -ne 'Keep' -or (Get-Content $kept) -ne 'User content' -or
    'Example.Other' -notin (Get-Item $foreign).Property) {
    throw 'Uninstall affected user data or another registration'
}
Test-Installation check $fixtures
Write-Host 'Uninstalled, owned registrations removed, unrelated files and handler preserved'

# Exercise the published predecessor on this disposable runner only. Keep the
# synthetic version fixtures above as separate downgrade and rollback checks.
if ($display -eq '0.1.0a12') {
    $release = 'https://github.com/RouvenWulff/LoudspeakerStudio/releases/download/v0.1.0-alpha.11'
    $stem = 'LoudspeakerStudio-0.1.0-alpha.11-Windows-x64'
    $legacy = Join-Path $env:RUNNER_TEMP "$stem-Setup.exe"
    $archive = Join-Path $env:RUNNER_TEMP "$stem.zip"
    $portable = Join-Path $env:RUNNER_TEMP 'Portable Ü Alpha 11'
    foreach ($item in @($legacy, $archive)) {
        $leaf = Split-Path -Leaf $item
        Invoke-WebRequest -Uri "$release/$leaf" -OutFile $item -MaximumRetryCount 2
    }
    if ((Get-FileHash $legacy).Hash -ne '131858e392f7147b3deae204a3923110702dafe65ade3e32ac45f5404cdfc48e' -or
        (Get-FileHash $archive).Hash -ne '8f5a11883067de94c03c9dc896d34bd02e5dee558b899f9f266433dcbf38f3b8') {
        throw 'Published Alpha 11 checksum mismatch'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $portable
    function Get-PortableInventory {
        Get-ChildItem -LiteralPath $portable -Recurse -File | Sort-Object FullName |
            ForEach-Object { $_.FullName + ':' + (Get-FileHash -LiteralPath $_.FullName).Hash }
    }
    $original = @(Get-PortableInventory)
    Invoke-VerifiedSetup $legacy $flags
    $old = Join-Path "$base\versions" (Get-ItemPropertyValue $state Slot)
    if ((Get-ItemPropertyValue $uninstall $numeric) -ne '0.1.0.11' -or
        !(Test-Path "$old\LoudspeakerStudio.exe")) { throw 'Expected Alpha 11' }
    Test-Installation check $fixtures
    Invoke-VerifiedSetup $setup $flags
    $new = Join-Path "$base\versions" (Get-ItemPropertyValue $state Slot)
    if ((Get-ItemPropertyValue $uninstall $numeric) -ne $current -or
        (Get-ItemPropertyValue $uninstall DisplayVersion) -ne '0.1.0 Alpha 12' -or
        (Test-Path "$old\LoudspeakerStudio.exe") -or
        $shell.CreateShortcut($start).TargetPath -ne "$new\LoudspeakerStudio.exe") {
        throw 'Alpha 11 to 12 upgrade failed'
    }
    Test-Installation installed $new
    Test-Installation check $fixtures
    if (Compare-Object $original @(Get-PortableInventory)) { throw 'Changed portable copy' }
    Write-Host 'Published Alpha 11 upgraded to Alpha 12 with old portable copy intact'
}
