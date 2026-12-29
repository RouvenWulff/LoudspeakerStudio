## Contents

LoudspeakerStudio/ is the complete Git snapshot for this build, including
the original application, tests, icon artwork, packaging configuration,
.github/workflows/windows-alpha.yml and tools/windows/. The native launcher,
runtime policy, its tests and generated resource and DLL-list recipes are
included there. See LoudspeakerStudio/LICENSE and tools/windows/THIRD-PARTY.md.
The latter describes replacement of LGPL libraries. Nothing in the application
requires a signature or a vendor key for rebuilding or library replacement.

build.json identifies the Windows job and its installed packages. SHA256SUMS
covers the files in this archive except the checksum list itself. Verify the
outer ZIP against its adjacent checksum before extraction. UPSTREAM.json
maps dependencies to their URLs and hashes. The upstream_sha256 field
is populated when a separate SHA-256 was used by the download helper.
The other archives were selected by revision or version. See Provenance/
for CPython's Sigstore record, the OpenBLAS build attestation and a Windows
wheel inventory. These records do not constitute a signature of this build.

## Rebuilding and modifying

Use Windows x64, CPython 3.13.17, Visual Studio x64 C build tools with a
Windows SDK, and a fresh virtual environment. From a Git checkout at the
recorded commit follow the steps in the Windows workflow, including
installing both dependency groups, the editable project and running
tools/windows/windows_bundle.py from a native x64 developer prompt.
For modifications to an extracted source tree, initialize a local Git
repository, add and commit that tree, and use that new revision for
GITHUB_SHA. For a local rebuild set GITHUB_RUN_ID and GITHUB_RUN_ATTEMPT
to local numerical identifiers. The builder requires its working output
dist/alpha to be absent. Keep the two ZIP tests enabled. See
LoudspeakerStudio/docs/windows-alpha.md for startup, deployment and
distribution checks. No bit-for-bit reproducibility is claimed.

The Windows application uses shared libraries under app/_internal.
To test a compatible replacement, close the application, copy the folder
and substitute matching x64 DLLs and extensions at their existing paths.
For changes to frozen modules, build and install your modified packages
in the isolated build environment and freeze again. Update the reviewed
binary hashes and import checks for modified NumPy builds. The Microsoft
compiler, SDK, UCRT, Windows and system-installed Visual C++ Redistributable
are external prerequisites.

## Dependency map

* CPython 3.13.17 and corresponding python/cpython-source-deps snapshots
  for OpenSSL, bzip2, SQLite, libffi, XZ and zlib are included. See
  PCbuild/get_externals.bat and PCbuild in CPython.
* Qt 6.12.1 and Qt for Python 6.12.1 include PySide and Shiboken. For
  Qt6Pdf use the separate Qt WebEngine 6.140.0 source with its Chromium
  and PDFium tree. This version matches the Pdf module reported by the
  6.12.1.140 wheel and the version resource of the shipped Qt6Pdf.dll.
  See Notices/Qt and Notices/PDF. The notice collection includes upstream
  components outside the minimal Windows package.
* NumPy 2.5.5 uses scipy-openblas64 0.3.34.237.2, build 596ed7c4
  with OpenBLAS 1ad90fb1. SciPy 1.18.1 uses scipy-openblas32 0.3.31.22.0,
  build db637abd with OpenBLAS 5ffbf38b. Place the corresponding OpenBLAS
  checkout at OpenBLAS/ in each openblas-libs build tree. GCC 10.3.0
  contains the runtime sources identified by both Windows BLAS binaries.
  The NumPy import-name edit and checksum adjustment are in windows_runtime.py.
* PyQtGraph 0.14.0 is included as its source tag and the original pure
  Python wheel. See Notices/Python for Turbo, Apache 2.0 and further
  software notices. Colorama, PyInstaller including its bootloader,
  contributed hooks and the pinned packaging tools are included.
* Use the licenses and build instructions in each upstream archive.
  The notices here supplement the license texts inside the Windows ZIP
  and original sources. Keep both archives available together.

## Optional Windows installer

installer.json binds the portable ZIP and Setup hashes to the revision,
build run and Inno Setup tool pin. The application bytes come from the
verified ZIP. Use the bootstrapper, checksum and publisher checks from
the Windows workflow and tools/release/inputs.json. From the project root
run `python -m tools.release.installer C:\path\to\ISCC.exe` after the
portable builder. See tools/windows/setup.iss, assets/icons/files and
docs/development/windows-installer.md. The unmodified compiler is a build
tool from https://github.com/jrsoftware/issrc/releases/tag/is-7_1_1.
Keep the original notices in the installer engine. The hosted installation
test is reserved for a disposable runner.


## Native macOS images

Use CPython 3.13.17 on a matching native Mac. Follow the isolated
Intel setup in LoudspeakerStudio/docs/development/mac-packaging.md
or the Apple Silicon job in LoudspeakerStudio/.github/workflows/ci.yml.
Install the macos-dev and macos-build groups in a fresh venv.
Install the project editable without build isolation. From the project
root set EXPECTED_ARCH to x86_64 or arm64, MAC_OUTPUT to a new directory
and the revision and run variables as above. Run
`python -m tools.release.macos`. Xcode command line tools, iconutil,
sips, codesign and hdiutil are build prerequisites. Use the upstream
Python, Qt, NumPy, SciPy, PyQtGraph and PyInstaller sources in this archive.
macOS provides system frameworks including Accelerate. The Windows-only
PE edits, compiler and installer steps do not apply. Macholib is a
build-time tool. The native launcher uses the PyInstaller bootloader.
See tools/macos/Notices.md for LGPL library replacement.


The macOS distribution uses PySide6, Shiboken and Qt 6.11.3. See
macOS/UPSTREAM.json for URL and hash pins. The macOS/ tarballs contain
the matching sources for the bindings, Qt libraries, plugins, Qt PDF
including the PDFium tree in Qt WebEngine, and build tools. See the
upstream LICENSES directories and macOS/Notices for accompanying
third-party text. The 6.12.1 artifacts in Upstream/ belong to Windows.
Never combine the two Qt runtimes in one environment.
