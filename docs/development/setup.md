# Development environment

Start with the [workspace guide](workspace.md). For native Windows
development on a configured Mac, consult the private VM instructions
maintained outside the checkout. Keep machine configuration outside Git.
See [maintenance notes](../development/maintenance-832e.md).

## Technology Stack

- Python
- PySide6 / Qt 6
- NumPy
- SciPy
- PyQtGraph
- SQLite for the [personal Driver Library](driver-library.md). Projects use the [project file format](project-format.md).
- pytest

## Local development

See [Contributing](../../CONTRIBUTING.md#set-up-a-checkout) for PowerShell
and POSIX activation commands. Use an isolated environment on each machine.

The initial environment was verified on Intel macOS 15.5 (x86_64) with
CPython 3.13.3 and pip 25.1.1. From the root of the
[LoudspeakerStudio repository](https://github.com/RouvenWulff/LoudspeakerStudio)
on macOS, run

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install "pip>=25.1"
python -m pip install --only-binary=:all: --group dev
python -m pip install --editable .
python -m pip check
QT_QPA_PLATFORM=offscreen python -m pytest
```

[Dependency groups](https://pip.pypa.io/en/stable/user_guide/#dependency-groups)
require pip 25.1 or later. If needed, run `python -m pip install --upgrade pip`
inside the activated environment before installing the group.
The `dev` group includes `runtime`. Use `--group runtime` alone to omit
development tools. The editable install links the `loudspeakerstudio` distribution to
[`src/loudspeakerstudio/`](../../src/loudspeakerstudio/) so Python source changes take effect
without reinstalling. Refresh the editable installation when project
metadata such as the version changes. Install the dependency group separately
as shown above.
Git ignores `.venv/`.

Use a separate environment for each checkout. The test session compares
the imported package path with this checkout in pytest and in isolated
Python processes (`-I` and `-IB`). These modes ignore `PYTHONPATH`. After
moving or copying a checkout, create its local environment and repeat the
editable install before running tests. A mismatch stops the source tests.
The independent packaged application checks still use their own runtime.

See the [architecture guide](architecture.md) for package responsibilities,
allowed imports and the testing strategy.

| Group | Verified direct dependencies |
| --- | --- |
| Runtime | PySide6 6.12.1 (Qt 6.12.1), NumPy 2.5.5, SciPy 1.18.1, PyQtGraph 0.14.0 |
| Development tools | pytest 9.2.0, pytest-qt 4.5.0, Ruff 0.17.7, mypy 2.4.1 |

[`pyproject.toml`](../../pyproject.toml) pins these eight versions and configures
pytest, Ruff and mypy. Indirect dependency versions may change on reinstall.
For Mac packaging and compatibility testing use the separate macos-dev
group with PySide6 6.11.3. Never infer support from wheel tags alone.
The development 6.12.1 bindings contain native files targeting macOS 26.
See [Mac packaging](mac-packaging.md) for the actual verification rules.

For historical platform evidence see the [validation record](../internal/development-status.md).

In [VS Code](https://code.visualstudio.com/docs/python/environments), open
the repository with the Microsoft Python extension enabled. Press
`Cmd+Shift+P`, run `Python: Select Interpreter` and choose
`.venv/bin/python`. Open a new terminal and run
`python -c "import sys; print(sys.executable)"` to confirm the path.

## UI test strategy

Use Qt Offscreen by default for automated interaction, dialog lifecycles,
data transfers, updates, undo, persistence, geometry and rendering checks.
For example, run a focused selection inside the active environment.

```sh
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_measurement_workspace.py
```

On Windows set `$env:QT_QPA_PLATFORM = "offscreen"` in the test shell
before starting pytest. Keep this setting local to the test process or
shell. Use temporary projects, preferences and databases.

Identify the specific risk before running any visible native test.
Examples include OS window ownership, native pickers, platform scaling
or a packaged launcher. Choose the smallest representative case on the
affected platform and automate remaining cases offscreen. For the Alpha 9
measurement import this means one Windows 11 check of the reported batch.
Check dialog construction and show events, plotted values and history
directly. Keep private inputs and evidence outside version control.

Record scope and limitations separately for automated tests, native
checks and owner acceptance. Only capture recordings, GIFs, videos or
review galleries on explicit request. Preserve numerical regressions,
functional coverage and required release checks.

## Launch the development application

After the editable installation above, run this command from the repository
root on macOS or Linux.

```sh
.venv/bin/python -m loudspeakerstudio
```

In Windows PowerShell, run `.\.venv\Scripts\python.exe -m loudspeakerstudio`.
Keep the repository's `assets/logo.png` in place.

On macOS, the development command can show **Python** in the native
application menu. The interpreter runs inside `Python.app`, and
[Qt reads the menu name from the host bundle](https://github.com/qt/qtbase/blob/v6.12.1/src/plugins/platforms/cocoa/qcocoahelpers.mm#L168-L183).
The [About action](https://doc.qt.io/qt-6/qaction.html#MenuRole-enum)
remains in that menu and opens LoudspeakerStudio's build information.
Reliable native naming requires a dedicated LoudspeakerStudio app bundle.
The development launch does not require changes to the interpreter.

## Developer examples

To inspect a routed example and a symbol sheet, run
`python -m loudspeakerstudio.dev_schematic` in the activated environment.
Switch versions and zoom out to inspect the full drawings. This separate
development project contains no measurements.

The [Python impedance API](architecture.md#complex-impedance-foundations)
evaluates individual passive components and converts measured impedance
with phase independently of the desktop. The
[frequency grid and interpolation API](architecture.md#simulation-frequency-grid-and-impedance-interpolation)
checks measurement coverage and evaluates complex electrical impedance
within measured limits. The [electrical network solver](../science/network-solver.md)
computes RMS node and branch voltages and currents for in-memory circuits.
For one amplifier source, [electrical response analysis](../science/electrical-response.md)
returns complex driver voltage ratios and complete system input impedance.

## Continuous integration

The [CI workflow](../../.github/workflows/ci.yml) keeps the complete
pull-request matrix for main. On `develop` use an authorized manual dispatch
with the exact SHA for the single native Apple Silicon job. See the
[hybrid procedure](hybrid-release.md). There is no automatic main push
matrix in this candidate. The following table describes PR checks on
[standard GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

| Configured target | Runner label |
| --- | --- |
| macOS 26, Intel x86_64 | `macos-26-intel` |
| macOS 26, Apple Silicon ARM64 | `macos-26` |
| Windows Server 2025, x86_64 | `windows-2025` |

Ubuntu is temporarily paused. See the [CI and release procedure](alpha-release.md)
for restoration, crash isolation and exact-revision pre-release gates.
For PRs, Ruff and strict typing run once on Apple Silicon.
The hybrid rehearsal runs those checks on the host.

Each job creates a fresh Python 3.13 virtual environment, installs the matching
`dev` or `macos-dev` group from `pyproject.toml` using prebuilt wheels and installs LoudspeakerStudio in
editable mode. To investigate a failure, open the affected job in **Actions**
and expand the first failing step. An installation error can indicate a missing
wheel for that platform. Later steps in that job are skipped on failure.
The other platforms continue independently.

| Check | What to look for in the log |
| --- | --- |
| `python -m pip check` | Missing or incompatible installed dependencies |
| `python -m tools.ci_tests 1` or `2` | Failing test names, tracebacks or Qt startup errors |
| `python -m ruff check .` | File locations and violated lint rules |
| `python -m ruff format --check .` | Files that need formatting |
| `python -m mypy --strict src tests tools` | Type errors under the project's strict settings |

The table of targets describes the configuration. Check the job results for
the specific commit to see which platforms passed. The tests cover package
boundaries, domain models, project operations and the desktop shell. CI runs
pytest with `QT_QPA_PLATFORM=offscreen`, so a pass does not verify native
window behavior, display scaling or other OS versions.
