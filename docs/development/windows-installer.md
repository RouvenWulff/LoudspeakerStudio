# Windows installer and file integration

Public Alpha 4 remains portable only. Alpha 5 offers the installer and
portable ZIP together. Update discovery is a manual Help action. The
application does not download or install application updates.

## One payload

The [Windows workflow](../../.github/workflows/windows-alpha.yml) freezes
once. After the extracted portable ZIP passes both launch checks, the
[installer builder](../../tools/release/installer.py) verifies the ZIP hash,
identity, file layout and embedded build record. It stages the same bytes,
including notices, source reference, outer launcher and private app folder.
Only the three document icons and a SHA-256 inventory are added at installation.
The application icon remains unchanged.

[Inno Setup 7.1.1 x64](https://github.com/jrsoftware/issrc/releases/tag/is-7_1_1)
supports a [non-elevated installation](https://jrsoftware.org/ishelp/topic_setup_privilegesrequired.htm),
shortcuts, uninstall logging and an x64 setup engine for this directory layout.
The workflow downloads the pinned bootstrapper from the publisher's repository,
checks the [locked SHA-256 and signer](../../tools/release/inputs.json) using
Authenticode before running it and uses a private compiler directory. The hash
also appears in the [WinGet manifest](https://github.com/microsoft/winget-pkgs/blob/master/manifests/j/JRSoftware/InnoSetup/7/7.1.1/JRSoftware.InnoSetup.7.installer.yaml).
Recheck provenance, [license](https://github.com/jrsoftware/issrc/blob/is-7_1_1/license.txt)
and signature on any pin change. These controls cover compiler acquisition.
LoudspeakerStudio and its installer remain unsigned. A checksum detects
changed bytes but cannot identify a publisher. Keep SmartScreen enabled.
[Reputation warnings](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)
may occur even for a newly signed file.

Future signing would require authorized key custody, signing and timestamping
both launchers before ZIP verification, signing the uninstaller and Setup,
verifying all signatures, and changing the identity checks before hashing
final artifacts. Never sign or repackage an approved rehearsal in place.
Keep GPL sources, Qt replacement instructions and the Inno Setup notices
with the [corresponding source](alpha-release.md#evidence-and-recovery).

## Setup appearance and options

The [wizard script](../../tools/windows/wizard.iss) shares a single header
across options, preparation errors, progress and completion. Early loader
errors, Windows dialogs and uninstall keep their own layouts. Inno's
[dynamic style](https://jrsoftware.org/ishelp/topic_setup_wizardstyle.htm)
reads Windows appearance at startup. Reopen Setup to change modes.
The light page uses the system window background. The dark page uses
[anthracite](https://jrsoftware.org/ishelp/topic_setup_wizardbackcolordynamicdark.htm).
High Contrast and `/NOSTYLE` disable custom styles. Buttons and checkboxes
keep their standard focus, keyboard and color handling. The red in the
approved study carries through to the banner. Control colors depend on
Windows and Inno's style.

The [artwork renderer](../../tools/release/installer_art.py) combines the
[original wordmark](../../assets/logo.png) with a [vector chassis, grid
and decorative crossover curves](../../assets/installer/banner.svg).
These curves do not represent measured or simulated data. The builder
writes a 2160 × 416 bitmap beside the script in the temporary compiler
directory. The first `dontcopy` entry keeps extraction ahead of the solid
payload. The wizard draws the subtitle and the release target's display
version on the canvas at runtime and scales the header to the window.
The version is also in the window title. Keep this artwork outside the
portable archive, installed inventory and file icons.

The Ready page replaces the separate task selection and summary. The
read-only destination supports selection and copying. Custom roots would
invalidate the default-directory check and could separate an existing
installation's recorded slot from the files that repair and removal manage.
Keep the path check even for command-line overrides. The desktop shortcut
starts unchecked on a clean profile and follows Inno's previous selection
and command-line task options. Launch starts checked for interactive Setup.
Finish uses the existing post-install launcher when selected and permitted
by restart handling. Silent runs keep their task settings and skip launch.
An older recognized version changes the wording to upgrade. Only the
existing preparation and verification checks decide whether to proceed.

## Install and replace

The [script](../../tools/windows/setup.iss) uses a fixed per-user AppId
of LoudspeakerStudio.Windows.x64 under the current user's local Programs
folder. The publisher label is the repository owner's public handle.
Each full installer supplies all files in a fresh numbered versions folder.
The four numeric alpha version fields are compared before replacement.
Equal versions permit repair. Skipped releases require no patch chain.
Do not infer binary identity from the display version alone.

The outer launcher holds a [running marker](https://jrsoftware.org/ishelp/topic_setup_appmutex.htm)
for the lifetime of the child. Multiple launches are intentional. Setup
and uninstall check the marker and acquire a maintenance marker that blocks
new launches. Neither asks Windows to terminate processes. Older ZIPs and
direct launches of the private executable may lack the marker. Close all
instances first. A global marker can also block maintenance in another session.

### Prerequisites and activation

The preparation gate extracts only the native checker before staging the
application. It runs the same [VC++ policy](../windows-alpha.md#native-startup-and-prerequisites)
as the portable launcher. A compatible runtime takes the offline path.
Missing, outdated or damaged installations trigger a consent dialog.
Silent runs never download or prompt for consent. Use
`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART` for unattended operation.
A blocked preparation returns exit code 7. Check the Setup log in the
Windows temporary directory for process results and validation failures.

The [Microsoft download pin](../../tools/windows/redist.iss) identifies
the reviewed x64 bundle. Before changing it, resolve Microsoft's
[x64 link](https://aka.ms/vc14/vc_redist.x64.exe), review the new version,
publisher, signature and product resources, and update the pin and tests
together. Setup locks the download against writes and deletion, verifies
SHA-256 and version, and runs a [statically linked verifier](../../tools/windows/redist_check.c).
It checks [Authenticode trust](https://learn.microsoft.com/en-us/windows/win32/seccrypto/example-c-program--verifying-the-signature-of-a-pe-file)
and the Microsoft signer and signed x64 product identity. The bootstrapper
itself is x86. Its [installation options](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)
use passive mode with restart suppressed. Microsoft handles elevation.
Cancellation, trust failures and failed repairs block the application.
Restart results require a manual restart and a fresh Setup run. Even a
successful result or an already-installed response requires a new probe.

Setup stages the manifest and files in a new slot during
[PrepareToInstall](https://jrsoftware.org/ishelp/topic_scriptevents.htm).
It verifies every digest and probes native Qt without opening user data.
File entry callbacks can swallow exceptions, so they cannot gate activation.
Only a successful probe permits Setup to create shortcuts and registrations.
Failure discards unchanged staged files and preserves the previous slot.
After a successful switch, retire the previous known inventory. Removal
requires a matching manifest and unchanged file hashes. Leave extra files,
modified files, redirected paths and unverifiable leftovers alone. Only
remove empty directories. Uninstall applies the same policy to the active
folder and checks shortcut targets and handler commands before removal.

Normal cancellation or failure uses Setup rollback. An unexpected power
loss can leave an inactive directory or incomplete shortcuts. Keep the old
payload and user data, rerun the same verified installer and check the new
registration. Do not delete the whole installation tree. Binaries and data
have separate recovery procedures. Installed and portable copies share the
same Qt identity and personal storage. Schema migration happens when the
library opens, with a [verified database backup](driver-library.md#personal-store).
Reinstalling binaries does not revert a database or project format.

## Explorer

Register per-user ProgIDs, [OpenWithProgids](https://learn.microsoft.com/en-us/windows/win32/shell/fa-file-types)
and [capabilities](https://learn.microsoft.com/en-us/windows/win32/shell/default-programs).
Leave extension defaults and UserChoice to Windows. If necessary use Open
with and select LoudspeakerStudio. Explorer may retain the existing default
application's icon until the user chooses a new default.

| Extension | Description | Explicit open |
| --- | --- | --- |
| .lss | LoudspeakerStudio Project | Normal project reader and recent-file handling |
| .lssd | LoudspeakerStudio Driver | Confirm before importing an independent entry |
| .lssl | LoudspeakerStudio Driver Library | Validate, then offer Merge by default or separately confirmed Replace with backup |

Each invocation passes one quoted absolute path to the outer executable.
The new process owns its window. Earlier sessions and unsaved drafts remain
open. Pending recovery prompts wait for the next start without a file.
Avoid editing the same project in two windows. The library's revision and
generation checks do not provide project file locking.

[Document artwork](../../assets/icons/files) includes the approved SVG
masters and transparent PNG variants. The [ICO packer](../../tools/windows/file_icons.py)
uses the original 16, 24, 32 and 256 pixel PNGs unchanged. Intermediate
48, 64 and 128 pixel frames use proportional downsampling of the 256 image.

## Native acceptance

The product owner manually accepted the corrected Windows installer
(`bec4fc0`, Windows build `50810117569.1`) for branding and visual presentation, early prerequisite
detection, consent before installation, automatic Microsoft Visual C++
runtime download, successful runtime installation and automatic continuation
of setup. This report covers that workflow only. It does not certify the
final Alpha 5 binaries, every desktop version or the remaining scenarios
below. Keep automated evidence separate.

Follow the [local distribution procedure](local-distribution.md) for a
verified handoff. Preserve the package path throughout manual testing.
Unrelated platform CI jobs can finish independently of Windows delivery.

For an internal acceptance run, dispatch the standalone Windows workflow
on the integrated revision. Enable `capture_wizard` to collect the native
options window at the runner's available DPI. After installation checks
and package upload, the [capture helper](../../tools/release/capture_wizard.py)
starts a separate copy of Setup for each appearance, captures only the
wizard, closes each preview process tree without installing and restores
the disposable profile's theme preference. Review the separate `wizard-`
artifact for actual theme and rendering. These images do not certify
other DPI settings, High Contrast or desktop Windows. Release workflows
do not request captures.

Use separate disposable standard-user profiles on **Windows 10 22H2 x64**
and **Windows 11 x64**. Record OS build, run, revision, hashes, scaling and
results separately. The [hosted check](../../tools/windows/verify-install.ps1)
uses a disposable Windows Server profile and synthetic data. It compares
installed files with the portable archive and all three ICOs, exercises
reinstallation with a missing file and simulates older and newer version
metadata with the same installer. It launches the verified commands with
Unicode paths, checks the project title, cancels both import dialogs and
tests replacement while running. It checks user files, a setting, shortcuts
and registry ownership across removal. This does not certify Explorer,
real cross-version upgrades, actual UAC consent or either desktop OS.
The [policy harness](../../tools/windows/test-runtime-flow.iss) substitutes
prerequisite observations and installation results. The hosted job verifies
the real Microsoft download without executing it and uses an offscreen Qt
probe to test failed first installation and failed replacement.

- [ ] Verify Setup, portable ZIP, guide and corresponding source against the
      rehearsal. Review the Windows path and native-library inventories.
      Stop on any mismatch. Leave security protections enabled.
- [ ] Start Setup separately in light, dark and High Contrast at 100%,
      125%, 150% and 200%. Check the original icon, version, visible
      separator and legible header on options, upgrade, failure, progress
      and completion. Check the footer and restart choices on a small screen.
- [ ] Use Tab, Shift+Tab, Alt+F, Alt+D, Alt+L, Space, Enter and Escape.
      Check focus and screen reader announcements. Select and copy a long
      Unicode path. Confirm that typing cannot change it and a different
      `/DIR` cannot bypass the preparation check.
- [ ] Exercise all four shortcut and launch combinations. Check Back after
      a preparation error, remembered shortcut choice, repair and upgrade.
      Confirm one launch on Finish only when selected and no launch on
      cancel, failure or pending restart. Repeat with `/SILENT` and
      `/VERYSILENT`, with and without `/TASKS=desktopicon`. Check for no
      application launch and verify shortcut targets after replacement.
- [ ] Try missing, outdated and working VC++ runtimes. Decline the download
      first. Verify retry after repair, offline startup, no application UAC
      prompt and correct Apps, Start menu and optional desktop entries.
- [ ] In a disposable Windows VM, exercise 14.34.31931, 14.44.35211 and
      a newer v14. Test interrupted download, declined UAC, actual Microsoft
      installation, restart instructions and successful retry. Confirm
      failure never launches the app or replaces a working installation.
- [ ] Start portable and installed copies. Verify matching projects and data
      paths, then test upgrade and uninstall with unsaved edits open.
      Both must stop without forcing a close. Check a second session.
- [ ] Exercise all three extensions via Open with and double-click at 100%,
      150% and 200%. Check descriptions, small and large icons, another
      default handler, Unicode, spaces, ampersands, percent signs, removed
      files, denied access, corrupt archives and unsupported versions.
- [ ] Cancel driver import and both library prompts. Verify Merge duplicates,
      confirmed Replace, rollback backup, stale editor conflicts, project
      independence and recovery on the next ordinary launch.
- [ ] Try repair, a skipped-version upgrade and a downgrade. Check retained
      settings, shortcuts, foreign files, absence of stale program files,
      and migration from the Alpha 4 portable profile using disposable data.
- [ ] On VM snapshots interrupt copying and activation, deny writes and
      exhaust disk space. Verify the previous payload survives, check repair,
      and confirm that a partial new payload is never selected.
- [ ] Uninstall. Check other associations, user files in the program folder,
      projects, database, sidecars, recovery backups, settings and the
      separate ZIP copy. Reinstall and verify the same user data.
