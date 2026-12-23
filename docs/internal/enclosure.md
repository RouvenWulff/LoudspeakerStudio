# Enclosure workspace requirements

**V6.5** extends Phase 8.2.7 with driver-specific selection and linked
net volume. The workspace shares physical port geometry across pages and
combines three projections. Phase 8.2.6 added balanced nominal wiring, partial displacement totals
and shared chart controls. Phase 8.2.5 introduced the V4 workspace, [Quick Entry](../science/quick-entry.md)
and shared access to [port and radiator tuning](../science/enclosure-tuning.md).
[Closed Box](../science/closed-box.md) provides the initial response model.
[Bass Reflex](../science/bass-reflex.md) shares this motor. [Passive Radiator](../science/passive-radiator.md)
adds a pressure-coupled mechanical load. Internal mode analysis remains future work under
the [agreed sequence](roadmap.md#enclosure-after-publication).
The current application supports [manual driver parameters](../development/architecture.md#manual-thiele-small-data)
and measurement-based crossover design. No cabinet model is required for
that workflow, now or in the future.

## One project and four conceptual views

Use **Drivers | Enclosure | Crossover** in one application. Keep a single
main Crossover workspace. A project may have no enclosure or several
independently editable, portable variants. Allow creating, naming,
duplicating and deleting variants such as Compact Closed Box, Monitor Bass
Reflex, Deep Bass Reflex and Floorstanding. Make driver associations
explicit and resolve affected references on deletion. Preserve the inputs
and choices required to reproduce each design. Compare variants through
a future extension of [version comparison and temporary references](product-requirements.md#version-comparison-and-temporary-reference).

| Internal view | Primary purpose |
| --- | --- |
| Design | Edit geometry, inspect the volume balance and position parts |
| Simulation | Select responses, contributions and limits for a variant |
| Resonances | Explore internal modes, size an absorber and eventually evaluate coupling |
| Driver Library | Maintain and compare personal drivers, including without an active project |

These four views describe the [V3 study](../design-studies/enclosure/README.md).
Resonances covers the full earlier **Modes & IHA** scope. Phase 8.1.1 supersedes
the fourth row for implementation. Open the [Driver Library](product-requirements.md#user-driver-library)
through its own tab under Drivers, even without loading a project. Keep the three project
workspaces in the order above.

Keep the V6.4 Simulation split with Enclosure Designs above Driver Parameters.
Expose one row per stored variant and a transient Closed Box preview for
each unused active driver. Only the first enclosure change creates project
data. Keep design commands on the list toolbar. Cabinet Designer and
Analysis use the same complete design selector. Retain all legacy volumes,
unassigned designs and repair actions. Keep passive assignments in tuning.
Follow the [native layout](ui-design-guidelines.md#enclosure-workspace).

### Variants and chambers

New variants own one Closed Box volume. Preserve chamber identities
internally. Only legacy projects with several chambers expose an
additional volume selector. Never combine or silently drop them.
Initializing an empty legacy variant is explicit. No controls add
further chambers. Duplicating a legacy variant preserves the complete set.

A chamber has an explicit principle and zero or more independent instances
of project drivers. Instances distinguish active drivers from passive
radiators. Duplication keeps references to the same project drivers and
renews all owned identities. Editing the shared driver in Drivers therefore
affects every reference. The Enclosure toolbar duplicates or deletes only
the variant. Use Drivers to duplicate the project driver for independent data.
Connection specifies [equal series strings in parallel](../science/quick-entry.md#balanced-nominal-wiring)
for identical active drivers. Keep pure choices across quantity changes.
Clear a fixed pair when its product no longer matches the population.
No physical placement or response calculation follows from it.

## Assignment rules

Phase 8.2.3-A derives the role from the shared project definition.
A passive radiator is driven mechanically. Exclude it from every crossover
candidate list, including preview, reuse and comparison, and block affected
legacy versions before solving. Preserve explicit polarity and topology
until the user resolves them. Validate inactive chambers and versions too.

Phase 8.2.3-A.1 uses separate [assignment controls](../user-guide/enclosure.md#assign-drivers)
for electrical drivers and passive radiators. Filter project and library
choices by section. Only a chamber with the Passive Radiator principle
offers the radiator section. Reject stale library targets and incompatible
roles. An assignment never changes the principle or chamber selection.
Changing the principle preserves inactive instances outside the volume
balance. Keep the instance UUID as the owner of the displacement override,
added tuning mass and future mounting position. Preserve both port shapes,
manual correction, targets and individual masses while inactive.

### Model identity and quantity

A volume may have no electrical driver, or multiple instances of one
project driver UUID. The same part number in another project record
is a distinct model. Reducing quantity removes trailing instances.
Choosing another model requires confirmation before publishing one
undoable assignment. Reuse matching instances and clear displacement
overrides only on changed models. Keep mixed legacy rows individually
visible until the user removes or explicitly replaces them. Do not
derive a single load for mixed records or unspecified wiring.
Use a single radiator model, quantity and shared trim per unit in each
volume. Preserve placement identities, local displacement and inactive
state. Group cards by project model. Preserve unequal legacy assignments
until the owner removes units or explicitly confirms replacement.
Disable common tuning and curves while these differences remain.

All three pages offer project, library and Quick Entry assignment.
Simulation also offers project-only import and explicit Save to Library.
Store only the independent driver definition. See the
[parameter identities and limitations](../science/quick-entry.md).

## Interactive Numeric Input Fields

Reuse the [7.4-F interaction](product-requirements.md#interactive-numeric-input-fields)
when implementing geometry and simulation inputs. Major Enclosure work
follows the external Alpha and requires separate scientific validation.

The approved increments below define the only two stepping modes.
Allow manual entry at any supported precision within the physical and
engineering constraints of the parameter.

| Parameter | Regular step | Shift / coarse step |
| --- | ---: | ---: |
| Cabinet height | 1 mm | 10 mm |
| Cabinet width | 1 mm | 10 mm |
| Cabinet depth | 1 mm | 10 mm |
| Material thickness | 1 mm | 5 mm |
| Bottom recess | 1 mm | 10 mm |
| Direct net volume | 0.1 L | 1 L |
| Displacement | 0.01 L | 0.1 L |
| Port length | 1 mm | 10 mm |
| Port diameter, width or height | 1 mm | 10 mm |
| Port count | 1 | 10 |
| Port wall or manual correction | 0.1 mm | 1 mm |
| Tuning frequency | 0.1 Hz | 1 Hz |
| Added mass | 0.1 g | 1 g |
| IHA volume | 0.1 L | 1 L |
| Input voltage | 0.01 V | 0.1 V |
| Series resistance | 0.1 Ω | 1 Ω |
| Series capacitor | 10 µF | 100 µF |
| Capacitor ESR | 0.01 Ω | 0.1 Ω |
| Input power | 1 W | 10 W |

After an accepted edit, give immediate feedback for supported dependent
quantities. These include gross and net internal volume, individual
displacement contributions, bass reflex tuning, acoustic frequency
response, f3, f6 and f10 markers, port velocity, cone excursion, maximum
SPL, internal standing-wave frequencies and internal Helmholtz absorber
behavior. Update other results only where the scientific model supports
them. Keep all research and validation requirements below.

## Drivers and model scope

Keep Thiele-Small parameters and related specifications on the project
driver definition. Support Fs, Qms, Qes, Qts, Vas, Re, Le, Sd, Xmax, Mms,
BL and Pe, plus scientifically justified inputs. Preserve entered values,
units and provenance. Keep Project Drivers manual. The existing optional
derivations in Quick Entry remain separate pending scientific review. Use SI units internally and
document conversions. Allow optional driver displacement and mechanical
installation dimensions. Missing parameters may limit a specific model
while leaving measured crossover work available.

Offer only **Closed Box**, **Bass Reflex** and **Passive Radiator** for
configuration. Implement their validated simulations in that order.
Later principles include fourth- and sixth-order Bandpass, Open Baffle,
Transmission Line and tapered quarter-wave tube (TQWT). Open Baffle and Transmission Line each need a dedicated scientific
model. A simple extension of a lumped closed-box model is insufficient.
Retain the longer-term interest in horns and separate baffle diffraction
research in [deferred features](product-requirements.md#deferred-features).

## Cabinet design and volume balance

### Volume definition

New designs start in Net Volume with a [one-time choice](../science/enclosure-alignment.md)
and either [Target Qtc](../science/closed-box.md#target-qtc) or a vented fit. Keep Fixed Volume on legacy chambers. Net Volume takes the final
air volume in litres. Preserve both definitions across toggles and copies.
For legacy dimensional cabinets seed only the first visit from a valid, positive dimensional result.
An unknown value stays blank. Replacing a previous manual value requires
an explicit edit. A copied value is a fixed
snapshot. Undo restores the previous definition in one step.
In Dimensions, a net edit changes the selected axis. Keep Adjust and construction
controls in Dimensions. Empty bottom recess means zero. Transfer from direct
volume uses explicit adoption of a
[geometric proposal](../science/enclosure-tuning.md#geometric-cabinet-proposals). See the [inverse and round-trip check](../science/enclosure-tuning.md#linked-cabinet-dimension).

All three models must use `models.volume.effective_volume` in m³.
A manual definition bypasses geometry and every displacement. In Dimensions,
deduct only known active contributions. Missing displacement leaves a
valid positive balance usable with recorded omissions. Keep volume
validity distinct from the availability of tuning and model inputs.

### Implemented in 8.2.2

Each chamber has one independent rectangular envelope. The outer dimensions
are authoritative. For each panel, an explicit thickness takes precedence
over the common value. The clear dimensions are

- `H = outer height − top − bottom − bottom recess`
- `W = outer width − left − right`
- `D = outer depth − front − rear`

Clear entry uses the inverse sums. Changing entry mode alone never stores
a converted or rounded value. Thickness edits hold the selected convention
fixed. Recess always moves the floor up from the external underside at
constant outer height. It is neither panel material nor an absorber.
The side section runs from front to rear. Rear elevation reverses left
and right. Dashed elevation edges show clear space behind the surface.
These projections make no joining or cutting assumptions.

Store lengths in metres and volumes in cubic metres. Display millimetres
and litres by multiplying each SI value by 1,000. Display gross and net litres to one decimal
and displacements to two. Focus leaves formatting unchanged. Keep full precision in the balance,
project, undo history and coupled solution. Gross volume is H × W × D.
Subtract each active and passive instance once, then bracing, crossover
and additional occupied space. A local instance value replaces its driver's
value, even at zero. Subtract the active physical port displacement once.
Phase 8.2.6 treats unknown displacements as zero only in the sum.
Preserve missing inputs and identify omissions in a tooltip. A missing
radiator or incomplete port can prevent tuning independently. Suppress
invalid dimensions and nonpositive net volumes. Keep calculations local
to the selected chamber.

### Further construction and balance requirements

Enter external width, height and depth. Apply a common material thickness
with independent overrides for the front baffle, rear, each side, top and
bottom. Model configurable panel joints. Derive and display internal
dimensions for each chamber. Measure **bottom recess** from the lower
cabinet edge to the underside of the bottom panel. Moving this floor
updates clear dimensions, usable volume, affected component positions,
clearances and dependent calculations.

- Given the external dimensions, calculate gross internal volume and usable
  net acoustic volume.
- Given a target net volume and selected fixed dimensions, solve for the
  remaining dimension chosen by the user. Recalculate dependent displacements
  during the solve and report infeasible geometry or unresolved constraints.

Show the gross internal volume and an itemized balance for drivers, round
tubes, rectangular ports and their construction, braces, crossover parts,
separate midrange chambers, internal Helmholtz absorbers, partitions and
user-defined volumes. Distinguish physical air, occupied construction volume
and acoustically effective volume. Account for each region once, including
shared boundaries and nested chambers. Show unknown optional displacements
and their impact while allowing calculations where justified. Propagate
every relevant edit to dependent geometry, volumes, tuning and results.

Place dimensionally accurate front, rear, side, sectional and top drawings beside
the inputs. Include a lid view, bottom detail and rotatable 3D view with
optional transparency. Show panel thickness, partitions, bracing, chambers
and internal components. Support direct manipulation of drivers, ports,
partitions, the floor and absorber lid where applicable, alongside exact
millimetre entry with NumericEdit. Check installation depth, collisions,
clearances and construction feasibility.

### Interactive construction after Alpha 7

The current drawing is a projection of one rectangular envelope. The
combined views share one scale and vertical origin. External dimensions
are authoritative. The front uses the left panel as its near edge, the
section uses the front panel and the rear uses the right panel. The
bottom recess moves the floor in all three views. At small widths reserve
label space and allow scrolling. A dimension hit selects a numeric field.

For a future interactive cabinet editor, keep physical positions in
metres relative to a documented cabinet datum. A rear view must reflect
the physical horizontal coordinate across cabinet width exactly once.
Derive each view and its inverse pointer mapping from the same geometry.
Keep screen-space targets, hit tolerances and zoom out of saved placements.
A section needs an explicit cut plane before it can show internal objects.

Synchronize driver, passive radiator and front or rear port placement
across orthographic views. Use **Smart-Guides** for centerline alignment,
symmetry and live dimension feedback. Evaluate boundaries, mounting
depth and collisions in physical space. Projected overlap alone cannot
establish contact. An optional horizontal top section, braces and absorber
structures need real geometry and clearance rules. None of these placements,
constraints or manufacturing details is implemented in the current drawing.

### Construction plans

Generate the dynamic print preview and PDF from the same geometry used
by the editor. Dimension the front, side, section, absorber lid and
enlarged bottom detail. Locate driver and port openings. Derive a cutting
list with individual panel dimensions, thicknesses, surface areas and
material requirements from the selected joints and construction.
Validate cutouts, material allowances, joints and fabrication constraints
before offering manufacturing dimensions. A conceptual drawing cannot
establish buildability. Construction plans are approved future scope.
DXF and CNC output remain unapproved proposals.

### Bass reflex tuning

Phase 8.2.4 implements [straight port and passive radiator estimates](../science/enclosure-tuning.md)
for Dimensions and Net Volume. Use the same calculated or prescribed net
volume for tuning and the central readout. A front mount is assumed.
Future geometry work includes both front and rear placement.
Investigate how position, internal wall proximity and cabinet geometry
affect end corrections. The study's wall approximation has no scientific
approval. For a chosen cross-section and port arrangement, solve for
physical length at a target tuning or for
tuning at a given length. Preserve all [port end correction requirements](product-requirements.md#bass-reflex-port-end-corrections),
including standard, geometry-corrected and manual modes. Validate against
real cabinets. Distinguish effective acoustic and physical lengths.
Resolve length, port displacement, net volume and tuning together. Check
installation constraints and report port air velocity.

## Simulation input review

See the [8.3.1 decisions](../science/closed-box.md) for the answers for sealed cabinets.
The following inventory records the earlier design questions.
Phase 8.2.3-B inventories active instances and volume through
`models.enclosure_inputs.chamber_inputs`. No solver or eligibility threshold
is defined. Invalid assignments retain their IDs for repair. Exclude dormant
radiators and ignore any retained electrical data on passive devices.
Keep explicit zero separate from an absent value. Invalid scalar inputs
are rejected at entry or load. Geometric conflicts and unavailable quantities
have separate issue codes. Only the dimensional net volume is derived.
The manual snapshot is independent once adopted.

| Current data | Questions for scientific review in 8.3.1 |
| --- | --- |
| Driver Fs in Hz, Re in Ω, Le in H, dimensionless Qms/Qes/Qts, Vas in m³, Sd in m², Mms in kg, Cms in m/N, Rms in kg/s and Bl in N/A | Fields are individually validated. Determine admissible independent sets, derivations, consistency tolerances, rounding and precedence for conflicting inputs. Validate the electrical impedance model and drive reference. No inferred defaults. |
| Passive radiator mechanical subset, including Mms with air load | Distinguish original moving mass, included load and added tuning mass per instance. Confirm mass reference, compliance, losses and diaphragm area conventions. Never infer area from frame diameter. |
| Xmax is one-way linear travel in m. Xmech is stored in m. Rated and peak powers use W. Le, Xmax and Xmech can be explicitly zero. | Establish peak, peak-to-peak and RMS conventions where relevant, test conditions, thermal limits and applicability of zero before predicting limits. Preserve unknown limits. |
| Catalog origin and per-measurement setup and source are available. Individual T/S values have no separate provenance. | Track dependencies and provenance of any future derived parameter separately from entered or imported values. Preserve originals when data disagree. |
| Chambers contain instance IDs, roles, volume and optional geometry. Straight ports and additional masses are per chamber and instance respectively. | Review the tuning assumptions and define damping, losses, excitation, polarity, electrical loading for series and parallel drivers and radiation references. Resolve shared outputs and conflicting classifications before solving. |

The editor converts litres, mH, cm², g, mm/N and mm at the boundary.
Review parameter subsets and feasibility per model independently. Keep
measurement-only crossover design available with incomplete specifications.

## Simulation

Independently validate each principle, its assumptions and applicability
before relying on its predictions. Include passive radiator excursion and
contribution where applicable. Compare different cabinets with one driver,
different drivers in the same cabinet, tunings, port geometries and variants
with and without an absorber. Extend temporary references to keep the
baseline stable while editing the comparison.

Develop each scientific model independently from publicly accessible
scientific foundations. Establish independent reference calculations and
validation before use. Proprietary Mathcad worksheets and third-party
simulation implementations are excluded as source code.

Frequency Response must allow independent visibility of each contribution.

| Chamber | Selectable traces |
| --- | --- |
| Closed Box | Driver SPL |
| Bass Reflex | Driver SPL, Port SPL, Total SPL |
| Passive Radiator | Driver SPL, Passive Radiator SPL, Total SPL |

For Total SPL, sum complex acoustic pressures with consistent phase,
reference position, propagation and radiation assumptions before converting
to level. Validate cancellation as well as reinforcement. Investigate port
end corrections, adjacent internal walls, rear clearance, driver and port
positions, higher-frequency radiation through the port and longitudinal
port resonances alongside the [standing wave](#internal-modes) and
[absorber](#internal-helmholtz-absorber) research. Preserve responsiveness
during interactive edits without substituting unverified predictions.

Reuse independent diagram selection and the common inspection and future
comparison tools where appropriate. Provide acoustic frequency response
with individual driver and port contributions and their coherent sum,
electrical impedance, acoustic phase, group delay, cone excursion, port
air velocity, maximum SPL and applicable mechanical and electrical limits.
Preserve complex responses. Support adjustable drive voltage and state its
convention, acoustic and electrical references, model assumptions, valid
frequency ranges and limitations for each result.

### Drive and limit displays

The current implementation uses terminal voltage. Later support choosing voltage or power as the
drive input. State RMS conventions, units and the electrical reference
used to relate voltage and power. Define the reference level and crossing
policy for f3 and the optional f6 and f10 markers. Predict absolute SPL only with sufficient
driver, drive, radiation and distance information. Document and validate
the assumptions for each model.

Show port air velocity with a visible warning where the applicable
limit is exceeded. Provide configurable, scientifically justified limits
and document their source, geometry, conditions and velocity convention.
No universal threshold is approved here. Compare predicted cone excursion
with the applicable displacement limits using consistent conventions.
For maximum SPL, show which supported mechanism limits each frequency,
including excursion, electrical or thermal constraints and port velocity
where applicable. Identify missing limits and the resulting uncertainty.

## Low Frequency Extension

Time-windowed measurements of drivers in their intended cabinet and baffle
may only be valid above a lower frequency boundary. Offer optional
supplementation from the associated enclosure and driver parameters in
the existing **Crossover driver properties**. Default to **disabled**.
Keep original recordings intact. Persist the association and calculation
settings per applicable driver and crossover version as reproducible project
data. Warn when a variant differs from the measured installation.

In Phases 8.4.1 and 8.4.2 keep geometry and configuration exclusively in Enclosure.
Crossover links an existing variant and chamber and provides direct navigation.
Follow the [planned SPL interaction](ui-design-guidelines.md#low-frequency-transition-controls).
Provide immediate interactive feedback in Enclosure too. Leave the merge
method open until independently investigated and validated.

Candidate advanced controls include **Measurement valid from**, blend width,
automatic level matching and phase alignment, and manual level and delay
adjustments. Set the measurement validity boundary independently of cabinet
resonance. For illustration only, use simulation below 200 Hz, a validated
transition from 200 to 350 Hz and the original measurement above 350 Hz.
Neither frequency is a fixed rule.

### Signal path and validation

1. Read the original complex acoustic driver response.
2. Obtain the simulated low-frequency response with its applicable sources.
3. Establish compatible voltage, level, acoustic and timing references.
4. Identify a scientifically supported overlap and transition interval.
5. Construct the combined complex driver response.
6. Apply the existing topology-aware crossover transfer once.
7. Sum the resulting acoustic contributions coherently.
8. Derive only supported spatial and other analysis results.

Investigate measurement distance, near-field and far-field relationships,
timing references and which enclosure effects are already measured.
The merge method remains open. Independently validate complex merging,
phase continuity, relative timing between drivers, level matching and
interference. A visually smooth trace
cannot establish these properties. Diagnose incompatible references or
insufficient overlap. Avoid arbitrary extrapolation, unjustified absolute
calibration, repeated baffle diffraction or crossover filtering, and double
counting of driver and port output.

For Alpha 7 use measured complex driver impedance for network calculations.
In the later integration phase optionally overlay simulated driver impedance through the upper merge
frequency with a distinct line and legend. Keep it separate from whole
crossover input impedance. The electrical transfer and load therefore still
reflect the measured installation. Changes in simulated tuning or volume
cannot predict the resulting change in electrical loading in this workflow.
Warn about incompatible references. Reconsider alternative electrical
inputs only after separate validation.

Count a shared port or passive radiator contribution once, even when
several drivers excite the chamber. Validate simultaneous sources and
relative phase before attributing chamber output to individual drivers.
Check whether baffle effects already exist in the recording or simulation
and prevent repeated application.

Simulated on-axis output establishes no off-axis coverage. Require explicit
evidence for any angular model and preserve measurement, interpolation,
mirroring and estimation provenance. Retain the [practical Spinorama limits](../science/spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
and [E90 restrictions](../science/rear-energy.md). Never fabricate measured directions.

Changes to a linked enclosure must invalidate dependent results and update
the main crossover responsively. Include the relevant variant and driver
settings in cache and request identity. Reject obsolete asynchronous work
across edits, project changes and version switches. Keep display preferences
separate from scientific configuration.

## Internal modes

For an ideal rectangular cavity use the specified eigenfrequency relation

```text
f(nx, ny, nz) = c/2 × sqrt((nx/W)² + (ny/H)² + (nz/D)²)
```

Use actual internal acoustic width W, height H and depth D in metres,
configurable or physically derived sound speed c in m/s and frequency in Hz.
Allow nonnegative integer orders, excluding (0, 0, 0). One, two or three
nonzero indices identify axial, tangential or oblique modes respectively.
Include higher orders. Label these as ideal eigenfrequencies. Measured
resonances and coupled systems require separate evidence.

Select a mode by frequency and show its pressure distribution, positive
and negative regions, nodes and antinodes in front, section and 3D views.
Allow optional animation. Include driver and port positions, partitions
and absorbers. Transfer the selected frequency to the IHA calculator.

Investigate material absorption, distribution and quantity,
frequency-dependent losses, excitation and observation positions, obstructions,
partitions and coupling to ports and diaphragms. Ideal geometry alone
cannot predict exact attenuation.

## Internal Helmholtz absorber

### Practical sizing

The maintainer selected the frequency-based single-opening method attributed
to Bernd Timmermanns and reports successful use in loudspeaker construction.
Preserve the following unit-specific relation at the calculation boundary.

```text
l = (234 × d²) / (f² × V) − (0.08 × d)
```

| Symbol | Quantity | Required unit |
| --- | --- | --- |
| l | Physical opening or neck length | cm |
| d | Opening diameter | mm |
| f | Target frequency | Hz |
| V | Absorber volume | litres |

The cited original is *Hobby HiFi* 1/2003, p. 15. Retain the
[public secondary account](https://www.der-akustische-untergrund.de/tipps-n-tricks/iha-berechnung-mit-basscade/)
and the [publisher's article index](https://www.timmermanns-verlag.de/223_Grundlagen.pdf).
This records the supplied method. Independent review of the complete
original article and validation of a future implementation remain open.
Exclude the alternative HIFI-FORUM cabinet-height formula and the historical
BassCADe factor of 1.057.

Accept a calculated cabinet mode, a measured resonance or a manually
entered target. Solve for diameter, physical length, absorber volume or
tuning frequency given the other quantities. In particular, use partition
thickness as neck length, solve for a circular hole, offer available drill
diameters and show the resulting tuning for the chosen drill. Reject
physically infeasible results. Investigate multiple openings separately.

### Installation and coupling

Use the full available internal width and depth at the base. The inner
faces of the left and right sides, front, rear and floor form five sides.
A separate horizontal lid carries the opening and port. Adjust clear
height, lid thickness, port diameter and length, opening position in the
top view of the lid, target mode, losses and damping. Moving the lid and
moving the floor are distinct operations. Use actual clear dimensions
for cavity volume. Account for the chamber, lid and neck exactly once
in the main volume balance. Reconcile cavity volume, partition
displacement and opening geometry with main chamber dimensions, remaining
volume, internal modes and bass reflex tuning. Re-evaluate the target when
the partition changes the chamber dimensions. Resolve that dependency
before presenting the design as tuned.

Sizing establishes a resonance estimate only. Distinguish coupling to a
mode, attenuation of that mode and the response of the complete system.
Predicting effectiveness requires a separate coupled cavity-resonator
model. Investigate coupling to individual and multiple modes, opening
location, driver excitation and observation positions, acoustic resistance,
neck losses, damping in both cavities, resonance splitting and changes
in modal quality factors.

Compare the original cabinet, the modified chamber with the opening closed
and the modified cabinet with the active absorber. Mark the selected target
and actual tuning. Separate geometry effects from resonator action.
Require analytical, numerical and experimental validation before presenting
attenuation curves or quantitative accuracy claims.

## Research leads

These are future investigations. No transition method or coupled model
has been validated or adopted through this checkpoint.

- Examine the Boxsim developer's historical description for version 1.20.
  It describes TSP calculation below fc, a gradual transition from fc to
  3 × fc and measurements above 3 × fc. Check its assumptions independently.
  Current Boxsim behavior remains unconfirmed.
- Compare VituixCAD Merger and REW Merge for overlap, timing and phase handling.
- Review Fahy and Schofield, [A note on the interaction between a Helmholtz resonator and an acoustic mode of an enclosure](https://doi.org/10.1016/0022-460X(80)90383-1).
- Review [Numerical modelling and experimental validation of coupled resonator-cavity systems](https://doi.org/10.1016/j.apacoust.2009.07.009).

## Proposed dependencies

Follow the [approved post-Alpha sequence](roadmap.md#enclosure-after-publication).
Driver and mechanical data precede interactive geometry and volume
accounting. Validate closed-box and bass-reflex models before using them
for operating limits. Internal modes inform practical IHA design.
Low Frequency Extension requires separately validated measurement
integration. Coupled absorber effectiveness, advanced enclosure types
and construction features remain distinct follow-up work.
