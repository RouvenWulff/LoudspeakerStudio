# Alpha 13 on the Intel iMac

Continue development on native x86_64 macOS 15.5. The product owner
accepted the optimized software renderer on the MacBook. Raster remains
the default. OpenGL is experimental because curve edges differ.
The steps below describe the original transfer. See the [current status](development-status.md#alpha-13-performance-engineering)
for the accepted Intel correction and separate validation results.

For ongoing development use the [current setup](../development/workspace.md).
Preserve the following procedure as historical transfer evidence.

## Restore from GitHub

Use a new directory. Preserve the existing Audit I checkout. The signed-off
application revision is `913da77462243d7482b7ae1a599cb96289f95599`.
The next revision `e60d638c40d50ceb83668d0c8f7d2d6d9f2c8596` records
acceptance. This guide follows in a documentation-only commit. Use the
full transfer SHA from the handover receipt for the exact snapshot.
If the branch has advanced, use `git switch --detach "$transfer"` with
that SHA assigned to transfer before checking the tree.

```sh
set -e
branch=technical/alpha13-performance-engineering
git clone --branch "$branch" --single-branch --no-tags https://github.com/RouvenWulff/LoudspeakerStudio.git LoudspeakerStudio-Alpha13-Intel
cd LoudspeakerStudio-Alpha13-Intel
git rev-parse HEAD
git ls-remote --exit-code origin "refs/heads/$branch"
git merge-base --is-ancestor 67565553839e1b2c79c2003ab87b435e388a4287 HEAD
git merge-base --is-ancestor 913da77462243d7482b7ae1a599cb96289f95599 HEAD
git diff --exit-code 913da77462243d7482b7ae1a599cb96289f95599 HEAD -- . ':(exclude)docs/**'
git fsck --full --no-dangling
```

## Native environment

Alpha 13 changes no dependencies relative to Audit I. Use the existing
macos-dev group for the Intel baseline with PySide6 6.11.3, NumPy 2.5.5,
SciPy 1.18.1 and pyqtgraph 0.14.0. The MacBook measurements used the dev
group with PySide6 6.12.1. The generic setup_macos.sh selects dev, so use
the explicit commands below. Keep the shared macOS pins unchanged.
No extra computation packages, GPU SDK or private launch scripts are
required. Start in a clean shell with native CPython 3.13 and no external
Qt plugin or framework overrides. Never transfer the ARM virtual environment.

```sh
unset PYTHONHOME PYTHONPATH QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
python3.13 -I -m venv .venv
.venv/bin/python -IB -c 'import platform,sys; assert platform.machine()=="x86_64" and sys.version_info[:2]==(3,13)'
.venv/bin/python -IB -m pip install --upgrade pip==26.2.2
.venv/bin/python -IB -m pip install --only-binary=:all: --group macos-dev
.venv/bin/python -IB -m pip install --no-deps -e .
.venv/bin/python -IB -m pip check
.venv/bin/python -IB -c 'from pathlib import Path; import loudspeakerstudio as app; assert Path(app.__file__).resolve().parent == Path("src/loudspeakerstudio").resolve(); import PySide6, numpy, scipy, pyqtgraph; from PySide6.QtCore import qVersion; print(PySide6.__version__, qVersion(), numpy.__version__, scipy.__version__, pyqtgraph.__version__)'
```

## Start the application

These are normal desktop launches using the current user's preferences.
Use a dedicated macOS account for a disposable manual session. For tests
and measurements follow [test isolation](../development/test-isolation.md)
in a separate environment before opening any window. The MacBook preview
launchers, session copies and private examples stay outside Git.

Default software rendering from the checkout root

```sh
env -u LSS_CHART_RENDERER QT_QPA_PLATFORM=cocoa .venv/bin/python -IB -m loudspeakerstudio
```

Explicit software rendering

```sh
LSS_CHART_RENDERER=raster QT_QPA_PLATFORM=cocoa .venv/bin/python -IB -m loudspeakerstudio
```

Optional GPU experiment in a new process

```sh
LSS_CHART_RENDERER=opengl QT_QPA_PLATFORM=cocoa .venv/bin/python -IB -m loudspeakerstudio
```

Missing OpenGL widgets or a failed context probe leave raster active.
Verify the actual viewport before reporting GPU results. Quit and use the
explicit raster command to return to the accepted path.

## Intel validation protocol

* Verify the native environment, source path, Qt libraries and Cocoa
  startup above. Confirm isolated settings and project paths in child
  processes. Use generated examples or disposable copies.
* No ARM-only kernel was added. M1 timing and memory results depend on
  vectorization, numeric libraries, cache size and thread scheduling.
  Compare Audit I and the candidate on the same Intel environment using
  the [numerical contracts](../development/algorithmic-performance.md).
  Include the eight extended-precision cases skipped on ARM where supported.
  Check scalar parity, phase, polarity, nulls, missing directions, Spinorama,
  both sonograms, exports and cache invalidation after edits and reloads.
* Target tests/test_active_network.py, tests/test_spatial_batches.py,
  tests/test_sonogram_raster.py, tests/test_wheel_frames.py and
  tests/test_chart_renderer.py. Exercise both sides of the four-row and
  300,000-sample bounds and the 960 × 361 parallel threshold. Check the
  extra worker for contention, stale results and shutdown on error.
* Follow the [interaction protocol](../development/live-chart-performance.md).
  Compare first edit, bursts around 45 ms, the 3 ms input slice, reversals
  and final values with single and six-panel layouts. Record latency,
  dropped frames and private memory during sustained raster use, including
  transient cabinet editors. Six-panel latency remains open.
* Check native and scaled displays, curve edges, labels, cursor alignment,
  resizing, layout changes and image export. Separately check the Intel
  machine's graphics driver, effective multisampling (four requested),
  context failure and raster fallback. Record Qt and hardware with results.
  Keep GPU observations separate from software acceptance.
