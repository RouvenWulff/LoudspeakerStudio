# Enclosure workspace requirements

**Approved future scope.** This document defines a major optional workspace.
Implementation, scientific validation and scheduling require separate work.
The current application supports [manual driver parameters](architecture.md#manual-thiele-small-data)
and measurement-based crossover design. No cabinet model is required for
that workflow, now or in the future.

## One project and three views

Use **Drivers | Enclosure | Crossover** in one application. Keep a single
main Crossover workspace. A project may have no enclosure or several
independently editable, portable variants. Allow creating, naming,
duplicating and deleting variants such as Compact Closed Box, Monitor Bass
Reflex, Deep Bass Reflex and Floorstanding. Make driver associations
explicit and resolve affected references on deletion. Preserve the inputs
and choices required to reproduce each design. Compare variants through
the future [snapshots and overlays](product-requirements.md#snapshots-and-comparisons).

| Internal view | Primary purpose |
| --- | --- |
| Design | Edit geometry, inspect the volume balance and position parts |
| Simulation | Select responses, contributions and limits for a variant |
| Modes & IHA | Explore internal modes, size an absorber and eventually evaluate coupling |

Allow roughly 30–35% of the width for contextual editing and 65–70% for
drawings, diagrams and analysis. Expand less frequent properties on demand.
Keep the main tasks inside the workspace. Follow established keyboard and
mouse conventions, support both themes and adapt to small windows and high
pixel densities. Earlier interactive previews are conceptual references.

## Interactive Numeric Input Fields

Reuse the [7.4-F interaction](product-requirements.md#interactive-numeric-input-fields)
when the future Enclosure workspace is developed. The shared input
behavior is planned before the external Alpha. Major Enclosure work
follows that release and requires separate scientific validation.

These are proposed starting values for usability trials. Choose fine
increments individually where meaningful. Respect supported units,
valid physical limits and engineering constraints.

| Parameter | Regular step | Coarse step |
| --- | ---: | ---: |
| Cabinet height | 1 mm | 10 mm |
| Cabinet width | 1 mm | 10 mm |
| Cabinet depth | 1 mm | 10 mm |
| Material thickness | 1 mm | 5 mm |
| Port length | 1 mm | 10 mm |
| Port diameter | 1 mm | 5 mm |
| IHA volume | 0.1 L | 1 L |
| Input voltage | 0.1 V | 1 V |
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
units and provenance. Distinguish derived quantities, compute them where
possible and flag inconsistent combinations. Use SI units internally and
document conversions. Allow optional driver displacement and mechanical
installation dimensions. Missing parameters may limit a specific model
while leaving measured crossover work available.

Start with **Closed Box** and **Bass Reflex**. Later work includes Passive
Radiator, fourth- and sixth-order Bandpass, Open Baffle and Transmission
Line. Open Baffle and Transmission Line each need a dedicated scientific
model. A simple extension of a lumped closed-box model is insufficient.
Retain the longer-term interest in horns and separate baffle diffraction
research in [deferred features](product-requirements.md#deferred-features).

## Cabinet design and volume balance

Enter external width, height and depth. Apply a common material thickness
with per-panel overrides, including the front baffle and rear panel.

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

Provide front, side or sectional, and rotatable 3D views with optional
transparency. Show panel thickness, partitions, bracing, chambers and
absorbers. Support interactive driver placement, exact millimetre entry and
port opening placement. Check installation depth, collisions, clearances
and construction feasibility. Later construction tools should generate
panel cutting lists, dimensioned drawings, documentation and exports.

### Bass reflex tuning

Support round, rectangular and multiple ports. For a chosen cross-section
and port arrangement, solve for physical length at a target tuning or for
tuning at a given length. Preserve all [port end correction requirements](product-requirements.md#bass-reflex-port-end-corrections),
including standard, geometry-corrected and manual modes. Validate against
real cabinets. Distinguish effective acoustic and physical lengths.
Resolve length, port displacement, net volume and tuning together. Check
installation constraints and report port air velocity.

## Simulation

Reuse independent diagram selection and the common inspection and future
comparison tools where appropriate. Provide acoustic frequency response
with individual driver and port contributions and their coherent sum,
electrical impedance, acoustic phase, group delay, cone excursion, port
air velocity, maximum SPL and applicable mechanical and electrical limits.
Preserve complex responses. Support adjustable drive voltage and state its
convention, acoustic and electrical references, model assumptions, valid
frequency ranges and limitations for each result.

### Drive and limit displays

For the future Simulation view, support choosing voltage or power as the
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

Candidate controls include **Use enclosure simulation**, enclosure version,
**Measurement valid from**, transition frequency or boundaries, blend width,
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

Independently validate complex merging, phase continuity, relative timing
between drivers, level matching and interference. A visually smooth trace
cannot establish these properties. Diagnose incompatible references or
insufficient overlap. Avoid arbitrary extrapolation, unjustified absolute
calibration, repeated baffle diffraction or crossover filtering, and double
counting of driver and port output.

Prefer measured impedance of the installed driver where appropriate. Allow
explicit selection of simulated impedance for an alternative enclosure.
Identify incompatible electrical and acoustic inputs before combining them.

Simulated on-axis output establishes no off-axis coverage. Require explicit
evidence for any angular model and preserve measurement, interpolation,
mirroring and estimation provenance. Retain the [practical Spinorama limits](spinorama.md#practical-spinorama-with-incomplete-angular-coverage)
and [E90 restrictions](rear-energy.md). Never fabricate measured directions.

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

The owner selected the frequency-based single-opening method attributed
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

Position the absorber in the cabinet. Reconcile cavity volume, partition
displacement and opening geometry with main chamber dimensions, remaining
volume, internal modes and bass reflex tuning. Re-evaluate the target when
the partition changes the chamber dimensions. Resolve that dependency
before presenting the design as tuned.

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

The [approved sequence](product-vision.md#approved-sequence) retains its
priorities. The [standalone external Alpha](product-vision.md#standalone-external-alpha)
precedes major Enclosure implementation. Enclosure has no assigned phase
number or implementation approval.

1. Driver TSP and mechanical properties
2. Cabinet geometry and volume accounting
3. Closed-box and bass-reflex scientific foundations
4. Interactive Enclosure workspace
5. Low Frequency Extension and main crossover integration
6. Internal standing-wave analysis
7. Practical IHA calculator
8. Coupled absorber effectiveness simulation
9. Advanced enclosure types and construction features
