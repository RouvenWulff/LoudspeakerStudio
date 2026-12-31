# Contributing to LoudspeakerStudio

Designers can contribute measurements, comparisons and reports without
writing code. Developers can start with the [architecture](docs/development/architecture.md)
and [development environment](docs/development/setup.md).

## Report a problem or propose a change

[Choose a report form](https://github.com/RouvenWulff/LoudspeakerStudio/issues/new/choose).
Give the version from About, operating system, CPU architecture and display
scaling where relevant. Describe the shortest repeatable steps, expected
behavior and actual result. A screenshot or a small project can help.

For a numerical discrepancy, include the circuit, component values, input
level, units, measurement distance, phase and timing references, angular
coverage and any mirroring. Identify the independent reference, settings
and frequencies where results diverge. State what is unknown.

Issues are public. Remove names, paths, serial numbers and private notes.
Projects embed measurements. Share only files you are authorized to distribute.
A synthetic example is welcome.

## Set up a checkout

Start new work from `develop`. See the [workspace guide](docs/development/workspace.md)
for the release boundary, interpreter selection and temporary checkouts.

Use CPython 3.13 and a local virtual environment. From the repository root
on macOS or Linux run

```sh
python3.13 -m venv .venv
source .venv/bin/activate
```

On Windows use PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

In the activated environment run

```sh
python -m pip install "pip>=25.1"
python -m pip install --only-binary=:all: --group dev
python -m pip install --editable .
python -m pip check
python -m loudspeakerstudio
```

## Check a change

Run the relevant pytest modules first. For example, use
`python -m pytest -W error tests/test_live_frames.py` for live diagram rendering.
For full local validation use

```sh
python -m pytest -W error
python -m ruff check .
python -m ruff format --check .
python -m mypy --strict src tests tools
git diff --check
```

For documentation alone, check links, rendering, paths and examples.
See [validation rules](AGENTS.md#risk-based-validation) for test scope.
Report the platforms checked and distinguish offscreen tests from native use.

## Prepare a contribution

- Discuss significant workflow, dependency and scientific changes first.
  A proposal remains open until the maintainer decides on it.
- Keep changes focused. Write technical documentation and code in English.
  Include regression tests, instructions to reproduce and affected documentation.
- Keep the simulation independent of Qt. Explain models, sources, assumptions,
  units, phase conventions and limits. Use independent reference cases,
  justify tolerances and reject unreliable results. Preserve extreme cases.
- Respect the [license](LICENSE) and third-party rights. Exclude credentials,
  private data, virtual environments and generated artifacts.
- In the pull request, summarize the effect, evidence and remaining limitations.
  See the [documentation index](docs/README.md) for the relevant guides.
