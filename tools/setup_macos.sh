#!/bin/sh
# Run from any checkout. Only a local Python 3.13 environment is modified.
set -eu
cd "$(dirname "$0")/.."
if [ ! -e .venv ]; then
    python3.13 -m venv .venv
fi
unset PYTHONHOME PYTHONPATH
export PYTHONNOUSERSITE=1
.venv/bin/python -c 'import sys, pathlib, platform
if (sys.version_info[:2] != (3, 13) or sys.prefix == sys.base_prefix
        or pathlib.Path(sys.prefix).resolve() != pathlib.Path(".venv").absolute()):
    sys.exit("Use a checkout-local Python 3.13 .venv.")
print(sys.executable, platform.machine())'
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --group dev
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m pip check
.venv/bin/python -c 'from pathlib import Path
import loudspeakerstudio
assert Path(loudspeakerstudio.__file__).resolve().parent == Path("src/loudspeakerstudio").resolve()'
