# Development status

## Committed milestones

The latest implementation commit is `6eeeb1c`. See the [architecture](architecture.md)
for module boundaries and the [README](../README.md) for setup and launch.

| Completed work | Git reference |
| --- | --- |
| Python tooling, modular package layout and cross-platform CI configuration | `cee4887`, `8fad702`, `6424f7e`, `6a2185e` |
| Immutable measurements, drivers, settings, circuits and crossover versions through Phase 1.5 project integration | `4b20472` through `7c31375` |
| Desktop shell, in-memory project and version management, themes and About dialog | `38a01b9`, `6349af7` |
| Single-file acoustic and impedance import, atomic acoustic batches and angle validation | `bddd78e`, `2cf1932` |
| Drivers workspace with validated property editing | `6c06c55` |
| [Measurement review, import, replacement, removal and plotting](measurement-import.md) in Drivers | `6eeeb1c` |

**Next phase — 2.6.** Scope remains to be confirmed with the owner.
No implementation is recorded for this phase.

## Limits and open decisions

- Projects live in memory only. Saving, reopening and driver library integration
  are unavailable. The ZIP-based `.sfp` format remains a proposal. Decide the
  project format and the library schema, storage details and user interface.
- Circuit editing and simulation are unavailable. Drivers plots show original
  measurements with fixed ranges and no project corrections. Import validation
  cannot establish compatible measurement references or angular coverage.
- Before simulation, resolve frequency alignment, interpolation, extrapolation,
  missing phase, incompatible references, distance correction and derived
  metrics. See [product requirements](product-requirements.md) for open
  decisions on mirroring, editor controls, diagrams and smoothing.

## Local validation

Each computer uses its own clone, local `.venv` and authenticated GitHub SSH
access. The records below do not establish results for a specific commit.

- **iMac, macOS Intel x86_64, Python 3.13.3.** The README documents initial
  environment verification on macOS 15.5 and local offscreen Qt testing.
  No current suite totals or native Qt result are recorded for this machine.
- **MacBook Air, macOS Apple Silicon ARM64, Python 3.13.18, PySide6 6.12.1.**
  The owner reported successful application startup and `pip check`.

| MacBook Air test run | Collected | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: | ---: |
| `QT_QPA_PLATFORM=offscreen python -m pytest -W error` | 755 | 747 | 8 | 0 |
| Native Qt | 755 | 744 | 8 | 3 |

The three native Qt failures in [test_driver_workspace.py](../tests/test_driver_workspace.py)
remain unresolved. Their cause has not been established.

- `test_keyboard_at_minimum_size`
- `test_classification_popup_cancel_and_explicit_choice`
- `test_tab_bar_background_and_active_indicator`

Windows and Linux are configured CI targets. No remote CI results are
confirmed here.
