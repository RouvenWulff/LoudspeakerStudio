# LoudspeakerStudio Windows Alpha notices

LoudspeakerStudio is free software under GNU GPL version 3. See LICENSE.txt
for the license and warranty disclaimer. SOURCE-CODE.txt identifies this
build and the matching companion download. Keep both archives available
together. The companion includes the source, build instructions and
additional third-party copyright and license texts in Notices/.

## Qt and Qt for Python

This program uses Qt, PySide6 and Shiboken under the GNU LGPL version 3.
Copyright The Qt Company Ltd and other contributors. See LICENSE.txt and
licenses/LGPL-3.0.txt. Qt PDF uses PDFium and third-party components
including Chromium code. See Notices/Qt and Notices/PDF in the companion.
Parts of this software are based on the work of the Independent JPEG Group.
Portions of this software are copyright © The FreeType Project
(www.freetype.org). All rights reserved.

You may modify and replace LGPL libraries and reverse engineer the program
to debug those modifications. Close the program, copy the folder and replace
compatible x64 DLLs, Python extensions and plugins under app/_internal/PySide6
or app/_internal/shiboken6 in place. Keep their relative paths and interfaces.
Rebuild with the supplied scripts for changes to frozen Python modules.
There is no application signature check on replacement libraries.

## Other software

- Python uses the Python Software Foundation license and accompanying
  terms in licenses/Python.txt. See also Notices/Python for incorporated
  software and OpenSSL 3 under Apache License 2.0.
- NumPy and SciPy use BSD-style licenses. See licenses/numpy and
  licenses/scipy for OpenBLAS, LAPACK, GCC runtime exception and other
  notices. In the packaged NumPy multiarray and FFT extensions only the
  Microsoft C++ import name and PE checksum were changed for deployment.
- PyQtGraph and Colorama use the MIT license. Keep licenses/pyqtgraph
  and licenses/colorama. The Turbo lookup table by Anton Mikhailov and
  contributors is used unchanged under Apache License 2.0.
  See Notices/Python in the companion.
- PyInstaller supplies the bootloader. See licenses/pyinstaller for the
  GPL exception and Apache-licensed portions.
- Windows supplies the Universal CRT. Install the current Microsoft
  Visual C++ v14 x64 Redistributable separately as described in README-DE.md.
  The application ZIP does not supply Microsoft runtime installers or DLLs.

## Installer

The optional installer uses [Inno Setup](https://jrsoftware.org/).
Copyright (C) 1997-2026 Jordan Russell. All rights reserved.
Portions Copyright (C) 2000-2026 Martijn Laan. All rights reserved.
Keep the original engine notices and website addresses. See the
[Inno Setup license](https://github.com/jrsoftware/issrc/blob/is-7_1_1/license.txt).
The portable application does not require the installer.
