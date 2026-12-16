# Development status

## Committed milestones

Phase 3.2 builds on Phase 3.1 (`8a2d510`). See the [architecture](architecture.md)
for module boundaries and the [README](../README.md) for setup and launch.

| Completed work | Git reference |
| --- | --- |
| Python tooling, modular package layout and cross-platform CI configuration | `cee4887`, `8fad702`, `6424f7e`, `6a2185e` |
| Immutable measurements, drivers, settings, circuits and crossover versions through Phase 1.5 project integration | `4b20472` through `7c31375` |
| Desktop shell, in-memory project and version management, themes and About dialog | `38a01b9`, `6349af7` |
| Single-file acoustic and impedance import, atomic acoustic batches and angle validation | `bddd78e`, `2cf1932` |
| Drivers workspace with validated property editing | `6c06c55` |
| [Measurement review, import, replacement, removal and plotting](measurement-import.md) in Drivers | `6eeeb1c` |
| Drivers refinements and interactive measurement diagrams (2.5.1 and 2.6) | `8e727cc` |
| Complex impedance and passive electrical component foundations (3.1) | `8a2d510` |

## Phase 3.2 — completed and reviewed

The [simulation API](architecture.md#simulation-frequency-grid-and-impedance-interpolation)
generates logarithmic grids (20 Hz to 20 kHz, 96 intervals per octave by
default), reports limiting measurements and requires explicit acceptance
of reduced coverage. Electrical impedance interpolation uses real and
imaginary parts over log frequency. It rejects missing phase and extrapolation.
Analytical components are evaluated directly. A finer grid cannot recover
missing detail. An interpolated zero does not establish a physical short.

On macOS ARM64 with Python 3.13.18, the offscreen suite with warnings as
errors collected 877 tests (803 prior to Phase 3.2, 55 initial additions
and 19 cancellation review cases). 869 passed and eight
existing extended-precision cases were skipped. Dependency consistency,
Ruff lint and formatting, and mypy passed. An isolated process ran the
documented example without loading Qt. No new native GUI or other-platform
results. Display smoothing remains a future requirement. Phase 3.3 has
not started.

The [cancellation correction](architecture.md#cancellation-and-precision)
recomputes sensitive components from the stored inputs with bounded
precision and exact rational checks. Both 200 Hz review cases now return
their exact results (0.5 Ω and 0 Ω). All 1,000 additional comparisons
against 140-digit base-10 logarithm references agreed after float64
rounding. Ordinary interpolation showed no slowdown in local timing
checks at 958 and 10,000 targets. Frequent severe cancellation costs
more. Unresolved rounding and underflow to zero raise explicit errors.

The final review reproduced both corrected results and verified 180
exact rational references across 30 interior positions, including zero
and adjacent signed residuals on both axes. With rational recognition
deliberately disabled for one exact zero, the fallback reported unresolved
cancellation after 64, 128 and 256 digits. The implementation and tests
were unchanged since the full run. Collection confirmed all 877 cases.

## Approved phases

The owner approved the native visual and functional review of both phases.

- **Phase 2.5.1** refined navigation, driver rows, classification, import
  diagnostics, curve counts, Show All and native Qt compatibility.
- **Phase 2.6** standardized dropdown placement and added independent Drivers
  [diagram controls](measurement-import.md#diagram-controls), measured phase,
  fitting and reset. Crossover diagrams remain unchanged.

## Phase 3.1 — completed and reviewed

The Qt-independent [impedance API](architecture.md#complex-impedance-foundations)
evaluates nominal R, L and C components and converts measured magnitude
and phase on the original frequency grid. Missing DCR or ESR contributes
0 Ω with an optional structured assumption diagnostic. Explicit zero and
unspecified values remain distinct. Missing measured phase is an error.
The final scientific review checked the RMS and positive-exponent phasor
convention, reactance signs, units, numerical limits and measurement fidelity.
Independent checks covered 2,000 component cases and 2,000 scalar phasors.
No grid alignment, network solver or desktop integration is included.

On macOS ARM64 with Python 3.13.18, the full offscreen suite with warnings
as errors collected 803 tests (767 existing and 36 new), passed 795 and
skipped eight existing extended-precision cases. No failures. Dependency
consistency, Ruff lint and formatting, and mypy passed. An isolated Python
process exercised both calculations without loading Qt. The final targeted
review passed all 44 impedance and package tests. No new native GUI
or other-platform results for this numerical phase.

## Pending items

- Remove **Fit to Data** during the next relevant diagram refinement.
  It remains available in the approved Phase 2.6 implementation.
- Verify physical mouse wheel behavior on the Intel iMac, including
  ordinary scrolling and Shift + scrolling on both measurement diagrams.
- Previously observed sporadic native Qt focus failures remain unresolved.
  See the Phase 2.5.1 and 2.6 validation notes below.

The measurement cursor remains future work.

## Phase 2.6 validation

On macOS 15.3.2 ARM64, Python 3.13.18 and PySide6 6.12.1, the full
offscreen suite with warnings as errors collected 767 tests, passed 759
and skipped the same eight extended-precision cases described below.
All 18 targeted native Qt checks passed. Dependency consistency, Ruff lint,
formatting and mypy passed. Native 2× captures covered dark and light
themes, phase overlays, menus and axis settings, including an 820 × 600
window with a larger font.

The native focus failures below did not recur in targeted testing.
Native dropdown confirmation and cancellation restored focus. Offscreen
popup dismissal can leave no active window even with the correct local
focus. The historical intermittent native finding remains unexplained.

Qt-injected wheel and secondary-click events cover direction, Shift, fine
deltas, duplicate suppression, momentum and menus. Automated checks
do not establish physical-device behavior or mixed-DPI screen handling.
See [input limitations](architecture.md#interactive-diagram-state).
No new platform results for Intel, Windows or Linux.

## Limits and open decisions

- Projects live in memory only. Saving, reopening and driver library integration
  are unavailable. The ZIP-based `.sfp` format remains a proposal. Decide the
  project format and the library schema, storage details and user interface.
- Circuit editing and network simulation are unavailable. Drivers plots show original
  measurements with adjustable views and no project corrections. Import validation
  cannot establish compatible measurement references or angular coverage.
- Network topology must eventually identify required measurements and handle
  zero impedance. Acoustic alignment, interpolation, missing phase, incompatible
  references, distance correction and derived metrics remain open.
  See [product requirements](product-requirements.md) for open
  decisions on mirroring, editor controls, diagrams and smoothing.

## Phase 2.5.1 local validation

On macOS 15.3.2 ARM64 with Python 3.13.18 and PySide6 6.12.1, both native
and offscreen `python -m pytest -W error` runs collected 758 tests each.
Each run passed 750 with 8 skipped and 0 failed. The eight existing skips
require extended precision or exponent range unavailable with this platform's
`longdouble`. All three native regressions below passed. An intermediate
GUI run also saw intermittent focus failures during editing, Tab traversal
and About link activation. They did not recur in isolated checks or the
final full run. Their cause remains unconfirmed.

Dependency consistency, Ruff lint and formatting, and mypy passed. Native
2× window captures covered both themes, a populated list, narrow layout,
large fonts and import errors. Other platforms have no new results here.

## Historical local validation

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

All three historical native failures in [test_driver_workspace.py](../tests/test_driver_workspace.py)
were reproduced on ARM64. Phase 2.5.1 addresses the following Qt behavior.

- `test_keyboard_at_minimum_size` — native Tab traversal skipped the Notes
  button. Explicit forward and reverse traversal includes Notes and the
  non-editable classification selector.
- `test_classification_popup_cancel_and_explicit_choice` — native menu
  flashing delayed popup closure. The selector disables flashing locally.
- `test_tab_bar_background_and_active_indicator` — the native document tab
  base covered the themed background. The tab bar omits that base.

Windows and Linux are configured CI targets. No remote CI results are
confirmed here.
