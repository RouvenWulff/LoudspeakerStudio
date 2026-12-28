# Windows x64 distribution

Preserve the releases, artifacts and records for
[Alpha 1](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.1)
at `3f24449`,
[Alpha 2](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.2)
at `aa1df3e` and
[Alpha 3](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.3)
at `d972236`. [Alpha 4](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.4)
at `29eeae8` uses `0.1.0a4`, display version `0.1.0 Alpha 4`
and Windows version `0.1.0.4` in both executables.

[Alpha 5](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.5)
at `6632e8a` introduced the installer and manual update checks.

Alpha 6 uses `0.1.0a6`, display version `0.1.0 Alpha 6`, Windows version
`0.1.0.6` and tag `v0.1.0-alpha.6`. The installer and portable ZIP share
one verified payload. See the [accepted scope](development/windows-installer.md#native-acceptance)
and [Alpha 6 release procedure](development/alpha-release.md).

[Alpha 6](https://github.com/RouvenWulff/LoudspeakerStudio/releases/tag/v0.1.0-alpha.6)
points to `6cfaa57`. Alpha 7 uses `0.1.0a7`, display version
`0.1.0 Alpha 7`, Windows version `0.1.0.7` and tag `v0.1.0-alpha.7`.
Alpha 8 uses `0.1.0a8`, display version `0.1.0 Alpha 8`, Windows version
`0.1.0.8` and tag `v0.1.0-alpha.8`. See [publication safeguards](development/alpha-release.md#alpha-8).

Alpha 9 uses `0.1.0a9`, display version `0.1.0 Alpha 9`, Windows version
`0.1.0.9` and tag `v0.1.0-alpha.9`. See [release checks](development/alpha-release.md#alpha-9).

Alpha 11 uses `0.1.0a11`, display version `0.1.0 Alpha 11`, Windows version
`0.1.0.11` and tag `v0.1.0-alpha.11`. Follow the
[Alpha 11 release procedure](development/alpha-release.md#alpha-11).

For subsequent builds run the [rehearsal](development/alpha-release.md) on the exact revision with
`publish=false`. Keep Setup, both archives, all three SHA-256 files and README-DE.md
together in the verified artifact. Record the run, attempt, artifact IDs,
digests and expiration for later promotion. Stop for native acceptance
before creating any draft, release or tag. Keep internal records separate.
See the [original Alpha scope](internal/history/alpha-plan.md#standalone-external-alpha)
and the [current roadmap](internal/roadmap.md).
No measured example project is tracked for redistribution. The [German tester guide](windows-alpha-de.md)
uses designers' own data. Keep the synthetic smoke fixture internal.

## Native startup and prerequisites

A Windows 11 x64 VM failed to start the application from both a shared Mac
folder and a local copy. PowerShell returned −1073741819 (0xc0000005).
Event Viewer identified System32 MSVCP140.dll 14.34.31931.0 at offset
0x13008. The previous runner used 14.52.37029. Installing the current
official x64 package enabled normal startup and a successful native UI
check with **the same previous binary**. This strongly implicates the
outdated runtime. Windows 11 startup and the runtime update dialog were subsequently
verified for Alpha 1. See [release evidence](internal/history/releases.md)
for the separate Alpha 4 acceptance and distribution checks.

The Windows loader resolves imports before entry. PyInstaller then
loads CPython. Importing the desktop entry module can load Qt, NumPy
and SciPy before Python installs local diagnostics. The outer
[LoudspeakerStudio.exe](../tools/windows/start.c) is therefore a native
GUI executable built without CRT linkage. The Windows SDK and MSVC are
build-only tools. The builder checks normal and delayed PE imports
against a short system DLL list and requires embedded version, icon and
manifest resources. No VC redistributable DLL is added to either layer.

The [Microsoft v14 guidance](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)
requires a runtime at least as recent as the relevant build tools.
For the revised installer and portable build, the supported deployment
minimum is [14.44.35211 for v143 14.44](https://learn.microsoft.com/en-us/lifecycle/faq/visual-c-faq).
The VC runtime consumers in the reviewed payload, including python313.dll
and Qt, use linker versions up to 14.44. The two newer executable
launchers do not import the runtime. CPython supplies 14.51.36247 DLLs
that packaging excludes. The earlier portable Alphas used that conservative
floor. Keep their original instructions with the binaries.

The [builder](../tools/windows/windows_runtime.py) checks normal and delayed
VC imports against the five 14.44.35211 reference DLLs in the pinned Qt
wheel before discarding them and separately checks System32 exports.
Review linker versions, imports, exports and dependency changes together.
These checks do not establish the exact crash threshold. Test a clean
machine at the minimum before claiming native compatibility. The portable
launcher opens the [Microsoft x64 download](https://aka.ms/vc14/vc_redist.x64.exe)
only through an explicit dialog action. Setup probes run without dialogs.

Read the [documented x64 registry data](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170)
in both registry views. Require Installed and compare the numeric major,
minor and build fields, cross-checking Version when present. Ignore
x86-only packages. Check System32 PE architecture and fixed file versions
as data. Require the deployment floor for MSVCP140 and VCRUNTIME140.
Auxiliary libraries have independent servicing revisions. Neither an exact
package/file match nor an upper bound on v14 updates is required.
Conflicting package data, invalid resources and missing components require
repair. This is a prerequisite check, not an integrity scan of every byte.

On success launch `app/LoudspeakerStudio.exe` by absolute Unicode path,
preserve the command line and wait for its exit code. The launcher
uses system DLL search paths and removes the current directory from
DLL search. The launcher uses no resident service, retry, telemetry or elevation.
The [optional installer](development/windows-installer.md) uses the same launcher. A failed process creation or nonzero exit reports a separate
code. Diagnostics can exist only after the application has initialized them.

The [policy test](../tools/windows/test_runtime.c) injects package and
file observations without changing the runner. Both ZIP checks still
use its real registry and files. Only blocking error dialogs are suppressed
in the unattended build. The [visible check](../tools/windows/visible.py)
uses regular startup, the windows plugin, event loop, visible main window,
diagram objects, Drivers and Crossover navigation and a controlled close.
A virtual runner session cannot certify physical display output, focus,
interactive dialogs, actual legacy systems or graphics drivers.

## Scientific evidence

- The [network regressions](../tests/test_network.py) use circuit laws,
  independent branch and mesh solutions, resistive dividers, first-order
  RC and RL filters, series resonance, LC crossovers, complex measured
  loads, notches and Zobel compensation. Keep the [solver limits](science/network-solver.md)
  and all extreme cases. [State tests](../tests/test_editing.py) cover
  exact node contraction, branch removal and invalid source shorts.
- The [acoustic](../tests/test_acoustic.py) and [summation](../tests/test_summation.py)
  tests cover calibrated and relative voltage, individual complex transfers,
  gain, timing, polarity, constructive addition, cancellation, unavailable
  measurements and undefined phase. Twice the coherent pressure gives
  20 log10(2) dB, approximately 6.0206 dB, provided the reference is unchanged.
- The additional [two-way check](../tests/test_portable_alpha.py) combines
  real importer paths, lossy second-order filters, reactive driver loads,
  gain, measured phase and simultaneous state overrides. With s = j2πf,
  a branch uses an inductor DCR + sL and a capacitor ESR + 1/(sC).
  Reduce the shunt and driver by adding their admittances. Divide that
  parallel impedance by the full branch impedance to obtain the complex
  voltage ratio. Sum branch admittances for input impedance. Add both
  filtered pressures coherently at 2.83 V RMS, using 20 µPa as the SPL
  reference. Bypassing the series coil and opening the shunt capacitor
  leave exactly the woofer load. Compare complex arrays using the existing
  network relative bound of 2 × 10⁻¹² and zero absolute floor.
- [Conventional delay](../tests/test_group_delay.py) includes pure delays,
  irregular grids, wraps, gaps and unresolved notches. [Spatial tests](../tests/test_spinorama.py)
  include independently weighted isotropic and dipole cases. [Sonograms](../tests/test_sonogram.py)
  preserve angular support, normalization, nulls and missing data.
  Measured phase remains preferred. Preserve the [reconstruction research](science/group-delay.md#boundary-experiments)
  outside production delay.
- A coverage gap motivated the combined test. No numerical changes are
  justified by this review. The Apple Silicon extended-precision skips are
  platform limitations. Insufficient angular support is a model limitation.
  The earlier [phase observation](user-guide/simulation-workspace.md#phase-44--deferred-validation)
  remains unresolved. Investigate conventions and numerical evidence during
  the post-publication VituixCAD comparison.

## Single-file transfer

[Project storage](development/project-format.md) embeds the graph, driver settings,
versions and assignments, source bytes, base filenames, import interpretation,
measured frequency, levels or impedance magnitudes and optional phases,
angles, planes and recording declarations. Samples use little-endian
binary64. ZIP member names use forward slashes and internal indices.
The file reader uses neither source directories nor a driver library.
Recovery metadata may contain a local absolute path in a separate journal.

[Transfer tests](../tests/test_portable_alpha.py) import eight synthetic
files for two drivers in a temporary directory, including non-ASCII names
and spaces. Two versions share the woofer and use independent tweeter
definitions. The tests include DCR, ESR, tolerance, gain and driver data.
They copy only the schema 3, 4 or 5 project, remove the synthetic sources,
check for leaked directory names and open the copy in an isolated Python
process with empty user directories. No GUI preferences or warm caches
participate. The comparison covers original bytes, metadata, samples,
versions, complex input impedance, both transfers, individual responses
and coherent sums at H0°, H30° and V30°. After editing a capacitor the
response must change, then reproduce from another fresh process.

This demonstrates single-file continuation under the tested runtime.
Driver symmetry travels with schema 5. System symmetry, rear estimation,
local presentation and transient references are separate. Match analysis settings when comparing results.
Original file headers, names, notes and user-entered text can disclose
private information even without a path dependency. Check before sharing.
Transfer a real authorized copy in both directions between machines before
claiming cross-OS equivalence. Windows runner tests repeat the local round
trip using Windows paths. They cannot establish this cross-machine result.

## Recovery and file safety

[Recovery tests](../tests/test_recovery.py) isolate all journals. P-46
closes with explicit discard, then checks the next startup. P-47 and P-48
exercise named and unnamed recovery with Save As, cancellation, driver
and version identity and preservation of the saved file. P-49 abandons
a child process lock after three writes and checks the older generation
when the newest project is absent, truncated or has malformed metadata.
Invalid non-null paths, including empty containers, must not become unnamed
projects. Validate the timestamp before displaying an offer. This automated
evidence does not change the [original native counts](internal/history/phase-75-acceptance.md).

[Archive tests](../tests/test_project_files.py) and [desktop workflows](../tests/test_file_management.py)
exercise strict schemas, invalid numbers and references, incomplete data,
denied flush or replacement, storage exhaustion, cancellation and nested
saves. The writer flushes, closes and validates a sibling temporary file
before replacement. The session validates before replacement of live state.
An unexpected loader exception preserves that state. Recovery locks are
per session. No software guarantee covers physical disk loss.

Reused regression coverage includes [stale results and shutdown](../tests/test_spatial_workspace.py),
[active sonogram refinement](../tests/test_adaptive_sonogram.py),
[version comparisons and replacement](../tests/test_comparison.py) and
[history](../tests/test_editing.py). Previous [native memory findings](development/adaptive-sonograms.md#memory)
show higher storage demand at high resolution and unexplained resident
growth during diagram changes. No long-term ceiling has been established.
Continue observation during Alpha without treating short tests as proof.

## Identity and local diagnostics

The installed version derives from [project metadata](../pyproject.toml).
Refresh an editable installation after changing that version. Source runs
show Development. Packaged runs use bundled build metadata with the job
number, attempt and revision. No Git client is consulted at runtime.
About shows the existing wordmark, release identity and runtime details.
Help provides **Copy System Information** and **Open Diagnostics Folder**.

Errors from application logging and uncaught Python exceptions go to
errors.log under Qt's per-user AppLocalDataLocation/Diagnostics. Two
rotated generations of approximately 256 KiB each supplement the current
file. Use exception classes and application module, function and line
numbers. Omit messages, locals, source text, personal paths and project
contents. Review locally before sharing. There are no automatic uploads.
Ordinary edits do not write log records. Locked or unwritable storage may
prevent logging. Native faults and failures before Python initialization
may leave no diagnostic record.

## Application icon

The outer native launcher and the inner PyInstaller executable use the
same [approved ICO](../assets/icons/app.ico). The build copies it unchanged
to the resource compiler's working directory. Qt uses all eight original
PNG sizes from `assets/icons` under the source root or the frozen resource
root. The original `assets/logo.png` is packaged separately for branding.

Before running either extracted startup check, the builder compares the
nine runtime PNG files with their sources. It resolves both executables'
PE icon groups and verifies the 16, 24, 32, 48, 64, 128 and 256 px images
against the corresponding PNG bytes. The 16 px artwork is independently
drawn. Include all eleven icon files, including both source SVGs, in the
corresponding Git snapshot for the source companion. Keep the approved
input ZIP outside the repository.

Local configuration and simulated resource tests cannot certify the
compiled executables or shell rendering. Check the extracted executable
resources on the runner and repeat the [native icon checks](internal/history/ersttest-de.md)
on the target desktop with each build.

## Automated release

Use the [manual release dispatch](development/alpha-release.md) for a pre-release.
This reuses the read-only Windows job below and automates all uploads,
including the complete corresponding sources. Only its separate publication
job can write a release. Keep native acceptance notes private.

## Manual Windows build

1. For a separately authorized standalone build, use the reviewed revision
   on the default branch. [Manual dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
   requires it there. Choose **Actions → Windows Alpha (installer and portable x64) →
   Run workflow** on the approved revision of main.
2. The [workflow](../.github/workflows/windows-alpha.yml) uses a clean
   [Windows Server 2025 x64 runner](https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md)
   with read-only repository permission. The selected CPython 3.13.17
   was available in the [Windows tool manifest](https://github.com/actions/python-versions/blob/main/versions-manifest.json)
   at review. The local Apple Silicon run uses 3.13.18. Keep the pinned
   windows-build group separate from normal desktop dependencies.
3. [PyInstaller](https://pypi.org/project/pyinstaller/6.22.3/) runs on
   Windows only, in windowed one-directory mode. The [builder](../tools/windows/windows_bundle.py)
   embeds the approved application icon and product and file versions.
   It collects the Qt platform plugin, shared libraries, application
   metadata and assets. The workflow never publishes a release.
4. A fresh extraction in an unrelated Unicode directory runs the actual
   executable with only system search paths, no Python or developer
   environment and a 120-second timeout. The [smoke test](../tools/windows/smoke.py)
   starts native Qt with a hidden window, synthetic project and private
   INI file, checks SciPy and NumPy, saves and reloads, checks the fresh
   toolbar and movement mode, opens Drivers to verify the compact symmetry
   label, tooltip and accessible description, returns to Crossover,
   waits for diagrams, checks electrical and acoustic results, renders
   PNG, PDF and BOM, then
   closes. Require exit zero and the expected frozen identity and platform.
   Then require successful visible startup through the same outer executable.
5. The [installer step](development/windows-installer.md#one-payload)
   verifies the compiler, packages the extracted ZIP and runs a disposable
   install, reinstall and uninstall check. Download the windows-alpha-build
   artifact containing the ZIP, Setup, both checksums, build.json and
   installer.json. Compare revision and hashes before the
   [native tests](development/windows-installer.md#native-acceptance). A checksum alone cannot authenticate
   an unsigned build.

## Distribution gates

For internal Windows testing, [index the verified package](development/local-distribution.md)
and deliver it once the Windows checks pass. Other platform jobs may still
be running. Require complete successful CI on the exact revision before
publication and follow the [release gates](development/alpha-release.md).

- **Build gate.** Resolve any runner, plugin, DLL, calculation, storage or
  executable test failure. A source smoke test cannot qualify a binary.
- **Compatibility.** [Qt 6.12](https://doc.qt.io/qt-6.12/windows.html)
  lists Windows 10 1809+ and Windows 11 on x64. [Python 3.13](https://docs.python.org/3.13/using/windows.html)
  and [PyInstaller](https://pyinstaller.org/en/latest/requirements.html)
  have lower documented floors. Package availability for win_amd64 was
  checked via PyPI and pip resolution. Wheel tags cannot prove the OS
  floor of every transitive DLL. Test the actual package on clean Windows
  10 and 11 x64 desktops with standard user permissions, no Python,
  offline operation and a read-only application folder. Exercise scaling,
  themes, icons, Ctrl shortcuts, native file dialogs, Unicode paths,
  locked destinations, restart and recovery, scientific plots, high
  resolution sonograms and exported files. Check runtime DLL availability
  without development tools. Server tests do not establish desktop support.
- **Before sharing.** Inspect the final file inventory and [notices](../tools/windows/THIRD-PARTY.md).
  Include the project license, Python terms, wheel notices, LGPL text and
  [PyInstaller exception](https://www.pyinstaller.org/en/stable/license.html).
  Keep Qt DLLs replaceable. Reconcile actual Qt modules, plugins and
  embedded third-party notices against the [Qt inventory](https://doc.qt.io/qt-6.12/licensing.html).
  Check [Qt for Python terms](https://doc.qt.io/qtforpython-6/),
  [source and relinking obligations](https://www.qt.io/development/open-source-lgpl-obligations),
  [GPL section 6](../LICENSE) and
  [Microsoft runtime redistribution rights](https://learn.microsoft.com/en-us/cpp/windows/choosing-a-deployment-method).
  Provide access to exact corresponding sources and build scripts alongside
  binary distribution. Do not rely on an upstream homepage or a private
  repository inaccessible to recipients. Include any missing copyright
  notices and runtime terms before providing the package to testers.
- **Known limitations.** No signing configuration was found in the repository.
  The Alpha is unsigned. Keep Windows security protections enabled.
  Signing and other platform packages are separate future decisions.

## Desktop redistribution build

Keep the original Alpha archive. Use a new directory per revision. Deliver
the tested Windows ZIP and installer with their checksums, the matching
`LoudspeakerStudio-Sources-<first 12 revision characters>.zip` with its
checksum and the German tester materials. Provide equivalent access
from the same download location without an extra fee under GPLv3 section
6(d). Keep both available for the duration of binary access. Do not rely
on a moving branch or expiring workflow artifact. The source companion
is assembled and verified separately before sharing. Include the exact
project snapshot, build files, matching upstream sources, third-party
notices, hashes, library replacement instructions and build notes.

[Desktop packaging](../tools/windows/windows_runtime.py) operates only
on the temporary PyInstaller copy. The QtGui hook collects input context
plugins. Only the unused virtual keyboard brings in Quick and QML here.
Windows input, accessibility and dialogs use qwindows. The widget and
diagram paths use raster painting. Omit the optional Mesa fallback and
Qt Help translations, retain the native plugins, Qt OpenGL bindings and
Qt PDF. Keep Schannel and Python's OpenSSL, omit the alternate Qt OpenSSL
backend and its separate DLL pair. Only Turbo is loaded from PyQtGraph's
palette data. Check Unicode input, accessibility, file selection, palette
loading and FFT in the application smoke test. Clipboard round trip runs
only in the disposable GitHub runner's frozen process.

Use [Windows UCRT](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment)
and the [current Microsoft v14 x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)
on the target system. Follow the [deployment minimum](#native-startup-and-prerequisites)
for the specific build. The two unsigned NumPy
extensions refer to a wheel-private MSVCP140 name. Verify exact input
digests before restoring that import name and updating the PE checksum.
Leave instructions, data and arithmetic untouched. Review new wheels
explicitly when updating pins. Inspect normal and delayed native imports
and check VC symbols against System32 before packaging. The runner has
development tools installed. Test the prerequisite on clean desktops too.
