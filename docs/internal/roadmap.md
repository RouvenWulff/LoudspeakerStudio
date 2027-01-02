# Product direction and roadmap

## Before further feature work

Alpha 12 is published. The [Alpha 13 raster baseline](development-status.md#alpha-13-performance-engineering)
is accepted for development on Intel and Apple Silicon. Keep synchronous
wheel updates visible in the [backlog](backlog.md). Review remaining
[E3–E6 work](backlog.md#remaining-audit-work) separately. Keep the possible
background update check separate. Physical baffle validation and phase controls
remain open. Phase 8.6-B needs a new decision.

[Alpha 10](development-status.md#alpha-10-published) shipped the driver-based
Simulation workflow and separate Cabinet Designer and Resonances pages.
[Manual review](acceptance-86a.md) is pending. Simulation remains an independent acoustic design tool.
The frozen target and combined physical workspace below are future work.

Alpha 9 integrates direct measurement import, DCR-2 and on-axis
Low Frequency Extension with temporary system comparisons. Physical
validation of the extension remains limited. Phase numbers below
identify work packages independently of priority.
Alpha 8 includes the 8.3.2-E maintenance work and 8.3.3.
Include the single-file angle suggestion and ZMA metadata correction.
Verify publication against GitHub Releases. Physical validation is pending.
See [maintenance notes](../development/maintenance-832e.md).

LoudspeakerStudio aims to make loudspeaker development scientifically
transparent and interactive on macOS, Windows and Linux. A designer
should be able to trace a curve to measured inputs, the electrical
network, the acoustic calculation and any explicit assumptions. Preserve
measurement resolution and report invalid inputs and limits openly.
Support experienced users without making occasional users learn a
circuit simulator first.

## Phase 8.6-A

Driver-based net-volume simulation and independent comparisons precede
construction. [Manual review](acceptance-86a.md) and any corrections come
first. Keep Alpha 9 unchanged.

## Phase 8.6-A1

Review the [acceptance corrections](acceptance-86a.md#a1-acceptance-checklist).
They include live named comparisons, direct cabinet positioning, T and
divided Window stock, clearance checks and the isolated brace detail.
The two physical pages share selection and remain separate.

## Phase 8.6-B

**Cabinet Designer & Acoustic Optimization** is planned only. Wait for a
separate request.

- Transfer a chosen simulation into an automatically dimensioned starting
  cabinet with 19 mm stock. Default to free construction. Offer independent
  volume and tuning-frequency locks and a persistent target/actual volume
  balance. Preserve a frozen acoustic target, Show Target, Update Target
  and direct acoustic comparison. Allow extra physical drivers without
  forcing an acoustic study.
- Integrate Resonances into Cabinet Designer. Use shared geometry without
  intermediate Apply/Discard states. Investigate position-dependent port
  output, enclosure and duct resonances, damping and internal Helmholtz
  absorbers including their coupled air volume. Require evidence for each
  physical effect before exposing predictions.
- Empty cabinet entry comes later. Multiple constructions per source are
  optional. Retain geometric baffle diffraction and bass extension method E.
  Exclude freely rotating 3D views and mechanical structural simulation.

## Available today

**Drivers** organizes project drivers and their acoustic and impedance
measurements. **Enclosure** organizes optional design variants, independent
chambers, geometry, volume balance, tuning, driver assignments and
[sealed](../science/closed-box.md), [vented](../science/bass-reflex.md) and
[passive radiator](../science/passive-radiator.md) responses in Alpha 8. **Crossover** combines schematic editing, passive networks,
complex driver responses, coherent summation and directional analysis.
The [tolerance tools](../user-guide/component-tolerances.md) are part
of Alpha 13 development following [manual acceptance on Intel macOS](development-status.md#alpha-13-component-tolerances).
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
9. **Alpha 7.** Deliver standalone Closed Box and Bass Reflex simulation,
   the [current balance correction](../science/current-balance.md), library
   import fix and lower-left schematic feedback. Keep enclosure integration
   in Crossover and passive radiator acoustics for later releases.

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
| 8.2.1 Workspace foundation | Native workspace, project integration, variants, chambers, principles and independent driver instances. |
| 8.2.2 Dimensions and balance | Implemented, manual review pending. Three resizable areas, side section and elevations. External and internal dimensions, common and individual panel thickness, gross and net [volume balance](enclosure.md#cabinet-design-and-volume-balance). Use [NumericEdit increments](enclosure.md#interactive-numeric-input-fields) and immediate feedback. |
| 8.2.3-A Passive radiator classification | Implemented, manual review pending. [Assignment rules](enclosure.md#assignment-rules) across Drivers, Enclosure and Crossover. |
| 8.2.3-A.1 Contextual assignment | Separate active and passive choices per chamber. Only explicit edits change the principle. |
| 8.2.3-B Volume and simulation preparation | Implemented, manual review pending. [Independent chamber definitions](enclosure.md#volume-definition) and a Qt-free input inventory. |
| 8.2.4 Tuning | Implemented, manual review pending. [Port tuning and displacement, passive radiator mass and modes](../science/enclosure-tuning.md), independent layouts and visible management actions. |
| 8.2.5 Enclosure V4 | Layout superseded by V6.3 and V6.4. Introduced one active model per volume, preserved development variants, [Quick Entry](../science/quick-entry.md), nominal wiring, interactive dimensions and configurable empty axes. |
| 8.2.6 Enclosure configuration | Implemented, native acceptance pending. Optional displacement, aligned inputs, balanced nominal connections and shared layout controls with independent chart preferences. |
| 8.2.7 Design configuration | Implemented, native acceptance pending. Shared Bass Reflex geometry, calculated displacement, three synchronized cabinet views and two-decimal volume presentation. |
| V6.5 native workspace | Provisionally accepted by the product owner. [Enclosure Designs](../user-guide/enclosure.md), consistent display precision and [geometric cabinet proposals](../user-guide/enclosure.md#compare-cabinet-proposals). Preserve driver identity and independent manual volume. |
| 8.3.1 Closed Box | [Model comparison](../science/impedance-models.md), manual impedance points, complex solver, live [sealed response](../science/closed-box.md) and independent verification. Implemented for manual review. |
| 8.3.2 Bass Reflex | Implemented for manual review. [Vented response](../science/bass-reflex.md), complex total, per-port speed, losses and [sealed target Qtc](../science/closed-box.md#target-qtc). |
| 8.3.2-A | [Starting recommendations, approximate flat vent tuning, GHP and BRHP](../science/enclosure-alignment.md) and 1 + 2 Analysis. Implemented for manual review. |
| 8.3.2-C | Simplified controls, local driver reuse, cutoff markers and in-plot warnings. Complete. |
| 8.3.2-D | [Source resistance and vent sizing](../science/enclosure-alignment.md), bidirectional tuning, whole-mm fabrication and stable focus. Manual review pending. |
| Alpha 7 | Standalone Enclosure through 8.3.2-D, existing Crossover features and the corrected solver. Require technical release validation. |
| 8.3.2-G | [Comparison decision](project-context.md#enclosure-comparison-decision--832-g) complete. Keep existing models. |
| 8.3.3 Passive Radiator | [Coupled solution](../science/passive-radiator.md), one model and common trim per unit, summed radiation and individual travel. Implemented for manual review. |
| 8.3.3-A | Direct measurement import and ambiguity checks implemented. |
| 8.3.3-B | [Automatic inductor parameters](../development/coil-references.md) and saved links implemented. |
| 8.3.3-C | [Empirical coil resistance](../science/coil-resistance.md) implemented for scientific and manual review. |
| 8.3.4 Engineering analysis | Extended analyses, characteristic quantities, operating limits and comprehensive scientific validation. |
| 8.3.5 Radiation space | Half and full space and simplified baffle step. Independently validate magnitude and phase. Defer detailed diffraction. |
| 8.4.1 Optional integration | [Low Frequency Extension](enclosure.md#low-frequency-extension) per driver and version, off by default. Link an explicit variant and chamber. |
| 8.4.2 Response merging | Phase-aware merging of measured and simulated low frequencies, level alignment, interactive lower and upper boundaries, live updates and measured impedance only. |
| 8.4.3 Validation and release preparation | Independent scientific validation, integration testing, performance checks and release preparation across both workspaces. |

### Crossover integration after Alpha 7

Review the [on-axis signal path](enclosure.md#signal-path-and-validation)
and [interaction](ui-design-guidelines.md#low-frequency-transition-controls).
Physical measurements of matched cabinets remain a separate validation
step. Keep electrical loading and angular data measured. Use valid arrays as one
unit. Independent filtering of sources sharing a chamber still needs
separate source attribution.

### Later design tools

Extend the bounded fit with additional justified families after review.
Study separate GHP and BRHP optimizers and joint optimization of C,
Vb and Fb. Plan a local product library, tapered ports, radiused ends
and flared mouths. Validate measured losses, clearance and speed before
extending the straight-bore screen. Assign one owner to each resistance
and capacitor when integrating with Crossover.
Keep automatic design proposals separate from the response solver.

### Free-Air Impedance Measurement

Plan a dedicated import with explicit mounting, excitation and temperature
instructions. Store separately from Crossover impedance in the library
and project, optionally in each. Offer Z1k and Z10k extraction with
explicit acceptance, T/S and model identification, and measured versus
simulated free-air comparison. None of these operations is enabled in 8.3.1.

### After Alpha 7

Review the [interactive cabinet editor](enclosure.md#interactive-construction-after-alpha-7)
with Phase 8.4.2 subdivisions and [8.4.3 internal chambers](../user-guide/enclosure.md#add-an-internal-chamber) and
[8.4.4 graphical placement](../user-guide/enclosure.md#position-components) plus
[8.4.5 physical room ownership](../user-guide/enclosure.md#build-a-shared-cabinet).
These stages are accepted. Review [8.4.6 construction braces](../user-guide/enclosure.md#add-braces)
and [8.6-A Simulation](../user-guide/enclosure.md#compare-designs-in-simulation)
plus [Resonances](../user-guide/enclosure.md#explore-resonances).
Review the rigid cavity and isolated longitudinal duct references.
Keep geometric baffle diffraction and Low Frequency Extension method E
as later work. Retain the [source and timing constraints](../development/architecture.md).
Validate complex domains in a separate [numerical study](../science/internal-modes.md#follow-up-for-nonrectangular-domains).
The released Alpha 9 baseline remains unchanged.

Defer full basket clearances, joints and
non-rectangular partitions, detailed baffle diffraction, position-dependent port
behavior, coupled [standing waves](enclosure.md#internal-modes), port leakage and
[internal Helmholtz absorbers](enclosure.md#internal-helmholtz-absorber).
Validate absorber sizing and coupled effectiveness separately. Retain
construction drawings, cutting lists and later principles including TML and TQWT.

### Proposed phase assignments

The following numbering and scheduling need maintainer approval. Neither
changes the Alpha scope or the start conditions for 8.1.

- A later phase could cover additional [principles](enclosure.md#drivers-and-model-scope),
  including fourth- and sixth-order bandpass systems, open baffle, transmission lines and TQWT.
- **8.7** could cover [construction plans](enclosure.md#construction-plans)
  and manufacturing documentation. The functionality is approved. Its
  implementation phase is open.
