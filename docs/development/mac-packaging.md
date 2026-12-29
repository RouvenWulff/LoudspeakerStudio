# Isolated macOS packaging

Run from the audited Git checkout. Use the same commit for scientific
checks, native tests, packages and sources. Keep older release evidence
with the release's original verification code. The published Alpha 12 DMGs
still require macOS 26.0. Their original receipt schema and dependency
set remain part of that tag.

## Intel build interpreter

The Intel Mac can use a signed python.org CPython distribution without
running its installer or changing the system Python. Use a new private
directory outside the repository. Do not mix the packaging interpreter
and the disposable guarded test environment. The example uses a fresh
shell. Keep the loader variables local to these trusted tools.

```sh
set -eu
umask 077
lab="$(mktemp -d "$HOME/Developer/mac-build.XXXXXXXX")"
curl -fsSL --proto '=https' -o "$lab/python.pkg" \
  https://www.python.org/ftp/python/3.13.17/python-3.13.17-macos11.pkg
(cd "$lab" && printf '%s  python.pkg\n' \
  3053592af66128269efab37fe7851a4894920b27c442aeec99ce4d34d17c07e3 | shasum -a 256 -c -)
pkgutil --check-signature "$lab/python.pkg" > "$lab/signature"
grep -F 'Developer ID Installer: Python Software Foundation (BMM5U3QVKW)' "$lab/signature"
pkgutil --expand-full "$lab/python.pkg" "$lab/expanded"
ln -s "$lab/expanded/Python_Framework.pkg/Payload" "$lab/Python.framework"
export DYLD_FRAMEWORK_PATH="$lab"
export DYLD_LIBRARY_PATH="$lab/Python.framework/Versions/3.13/lib"
export SSL_CERT_FILE=/etc/ssl/cert.pem
"$lab/Python.framework/Versions/3.13/bin/python3.13" -m venv "$lab/pack"
builder="$lab/pack/bin/python"
"$builder" -m pip install pip==26.3.1
"$builder" -m pip install --only-binary=:all: --group macos-dev --group macos-build
"$builder" -m pip install --no-build-isolation --no-deps --editable .
"$builder" -m pip check
export LSS_BUILD_PYTHON="$builder"
export LSS_DYLD_FRAMEWORK_PATH="$DYLD_FRAMEWORK_PATH"
export LSS_DYLD_LIBRARY_PATH="$DYLD_LIBRARY_PATH"
export LSS_SSL_CERT_FILE="$SSL_CERT_FILE"
unset DYLD_FRAMEWORK_PATH DYLD_LIBRARY_PATH SSL_CERT_FILE
```

Use the **non-free-threaded** framework. The hybrid orchestrator passes
the three prefixed variables only where needed. Never persist them in
a login profile. Do not pass them to packaged copies. Build the test
environment separately with the same CPython and macOS dependency groups,
following [test isolation](test-isolation.md). The hosted ARM job uses
native CPython on its own architecture without local loader overrides.

## Why these pins differ

The public release's PySide6 and Shiboken 6.12.1 bindings declare
macOS 26.0 in both slices despite an earlier wheel tag and Qt framework
target. The 6.12.0 bindings also declare 26.0. The Mac groups pin the
complete 6.11.3 family. Keep the Windows runtime and its sources intact.
The new source companion includes additional macOS Qt source tarballs
and extracted third-party notices. Set `LSS_MAC_SOURCE_CACHE` to a
dedicated, trusted directory to reuse those tarballs. Existing files
with mismatching SHA-256 stop the operation.

The native check walks each Mach-O and compares deployment targets.
SDK versions and wheel names do not establish compatibility. The
reviewed maximum target is 15.0.0. The application declares the actual
tested host version on each CPU, which may be higher. A build on Intel
15.5 offers no proof for ARM on 15.5 or for any Mac on 14.4. Consult
the separate verification receipts before drafting platform instructions.
Ad hoc signing checks bundle integrity. It provides neither a Developer ID
nor Apple notarization. See the [installation guide](../macos.md).
