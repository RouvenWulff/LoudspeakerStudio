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

1. **Published.** [Alpha 5](../../CHANGELOG.md) added a Windows installer.
2. **Ongoing.** Collect feedback on real designs and reproduce problems with
   shareable inputs. Use the [backlog](backlog.md) for triage.
3. **7.8-H.** Repository documentation and project knowledge consolidated.
4. **7.9-A.** Completed the audit of performance, architecture and source.
   Keep the [historical evidence](history/README.md#performance-and-rendering).
5. **7.9-B.** Electrical reuse and incremental schematic updates (B1 and B2)
   passed local manual acceptance. B3 through B8 are postponed.
6. **Driver preparation.** The [personal Driver Library](../user-guide/driver-library.md)
   passed manual functional and visual acceptance for 8.1 through 8.1.6. Feature work is closed for this milestone.
7. **Windows distribution and updates.** Alpha 5 offers the installer,
   portable ZIP and manual GitHub release discovery.
8. **Alpha 6 maintenance.** Smart-Guides and intermediate wire contacts
   passed manual acceptance. Keep the Alpha 5 project format.
9. **Enclosure.** Plan Alpha 7 after Phase 8.4 validation and before 8.5.
   Preserve the internal phase numbers and the boundaries below.

This order supersedes the earlier idea of starting 8.1 immediately alongside
Alpha maintenance. No feedback quota is required. The earlier [Alpha plan](history/alpha-plan.md)
records the original scope. Keep independent scientific comparisons open.
The [backlog](backlog.md) separates future capabilities from research and exclusions.

## Windows distribution and updates

Alpha 5 provides the [Windows installer](../development/windows-installer.md)
and manual **Help → Check for Updates…**. Public GitHub prereleases are
included during Alpha. See [manual acceptance](../development/windows-installer.md#native-acceptance)
for the owner's tested scope.

Defer a complete automatic update system provisionally until before Beta.
Plan optional background discovery, channels and deferral separately from
package retrieval. Distinguish installed and portable copies. Require
publisher authentication, integrity checks, explicit consent, recovery on
failure and protection of unsaved work before executing updates. Preserve
offline use and test skipped versions and schema migrations. Signing remains
open. These capabilities are outside Alpha 5.

## Enclosure after publication

Keep one application and project with **Drivers | Enclosure | Crossover**. Reserve navigation and
toolbar space for future workspaces. [Enclosure](enclosure.md) is optional.
Measured crossover design stays independent of it.

| Phase | Approved scope and boundaries |
| --- | --- |
| 8.1 Driver preparation | [Offline Driver Library](product-requirements.md#user-driver-library) under Drivers. Phase 8.1.1 refines navigation, mechanical illustrations, both measurement plots, provenance, searchable comparison, PDF exchange and safe project upgrades. Phase 8.1.2 integrates measurement editing, expands comparison and confirms direct Discard. Phase 8.1.3 shares column widths, simplifies measurement details and keeps drafts visible while filtering. Phase 8.1.4 aligns the list toolbars, headers and measurement controls. Manual acceptance is complete. |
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
