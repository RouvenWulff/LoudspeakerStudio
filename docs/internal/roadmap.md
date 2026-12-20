# Product direction and roadmap

LoudspeakerStudio aims to make loudspeaker development scientifically
transparent and interactive on macOS, Windows and Linux. A designer
should be able to trace a curve to measured inputs, the electrical
network, the acoustic calculation and any explicit assumptions. Preserve
measurement resolution and report invalid inputs and limits openly.
Support experienced users without making occasional users learn a
circuit simulator first.

## Available today

**Drivers** organizes project drivers and their acoustic and impedance
measurements. **Crossover** combines schematic editing, passive networks,
complex driver responses, coherent summation and directional analysis.
Multiple versions support alternative designs. Six independently selectable
diagrams can inspect shared simulation results. Available-domain, partial
and estimated spatial results have different meanings and coverage limits.
Use [graphics and purchasing exports](../user-guide/export.md) to share a view or plan a build.

Projects embed measurement data. Cross-machine verification remains open. A measured-data
crossover must always work without a cabinet model, driver coordinates
or geometric simulation. Keep the desktop workflow offline, with no
mandatory manufacturer database, online service or cloud account.

## Approved sequence

1. **Published.** [Alpha 4](history/releases.md) is the external Windows baseline.
2. **Ongoing.** Collect feedback on real designs and reproduce problems with
   shareable inputs. Use the [backlog](backlog.md) for triage.
3. **7.8-H.** Repository documentation and project knowledge consolidated.
4. **Next engineering task.** Audit performance and source code comprehensively.
   Distinguish input delivery, calculation, presentation and resource lifetime.
   Compare against the [historical evidence](history/README.md#performance-and-rendering).
5. **After measurement.** Select optimizations on evidence, preserve numerical
   behavior and verify responsiveness. The implementation technology is open.
6. **Driver preparation.** Review Thiele–Small parameters (TSP) and prepare
   the personal driver library before cabinet work.
7. **Enclosure.** Develop the optional workspace within the boundaries below.

This order supersedes the earlier idea of starting 8.1 immediately alongside
Alpha maintenance. No feedback quota is required. The earlier [Alpha plan](history/alpha-plan.md)
records the original scope. Keep independent scientific comparisons open.
The [backlog](backlog.md) separates future capabilities from research and exclusions.

## Enclosure after publication

Keep one application and project with **Drivers | Enclosure | Crossover**. Reserve navigation and
toolbar space for future workspaces. [Enclosure](enclosure.md) is optional.
Measured crossover design stays independent of it.

| Phase | Approved scope and boundaries |
| --- | --- |
| 8.1 Driver preparation | Manual [Thiele-Small fields](../development/architecture.md#manual-thiele-small-data), input validation, saved project drivers and embedded measurements exist. Review parameter completeness, units, consistency and provenance. Complete the [personal offline driver library](product-requirements.md#user-driver-library), including user import and export. The reusable library is still future work. Copy drivers and measurements into projects so library edits or deletion cannot affect them. |
| 8.2 Design | Build the integrated [geometry and volume editor](enclosure.md#cabinet-design-and-volume-balance) for sealed and bass-reflex designs. Cover internal and external dimensions, thickness, gross and net volume, driver, port and bracing displacement, port length and diameter. Apply the [approved regular and Shift increments](enclosure.md#interactive-numeric-input-fields) with NumericEdit and immediate dependent updates. |
| 8.3 Simulation | Validate [response and limits](enclosure.md#simulation), including f3, f6, f10, impedance, group delay, excursion, port contribution and air velocity, warnings, maximum SPL, voltage and power modes. Document and independently validate parameter conventions, physical assumptions and limits. |
| 8.4 Standing waves and IHA | Relate [internal modes](enclosure.md#internal-modes) to dimensions and design and tune the [absorber](enclosure.md#internal-helmholtz-absorber). Investigate and independently verify the Timmermanns-related formula and assumptions. Keep experimental coupling and effectiveness predictions separate from verified results. |
| 8.5 Crossover integration | Investigate [low-frequency extension](enclosure.md#low-frequency-extension) without changing imported data. Justify overlap, amplitude, phase and reference alignment before merging. Prevent double counting measured enclosure effects. The merge method is unresolved. |

### Phase 8.5 integration

Keep geometry and configuration in Enclosure. Link an existing variant from
Crossover, with direct navigation. Low Frequency Extension defaults to off.
Only for an applicable selected driver with simulation enabled, synchronize
start and end in Component Properties with two draggable SPL boundaries and
a shaded interval. Both workspaces need immediate feedback. Keep recordings
intact and apply the network transfer once. The [signal path](enclosure.md#signal-path-and-validation)
and [interaction](ui-design-guidelines.md#phase-85-transition-controls) are
agreed. Frequency bounds in examples, alignment and the physical merge
method still require investigation and independent validation.

### Proposed phase assignments

The following numbering and scheduling need maintainer approval. Neither
changes the Alpha scope or the start conditions for 8.1.

- **8.6** could cover additional [principles](enclosure.md#drivers-and-model-scope),
  including passive radiators and fourth- and sixth-order bandpass systems.
- **8.7** could cover [construction plans](enclosure.md#construction-plans)
  and manufacturing documentation. The functionality is approved. Its
  implementation phase is open.
