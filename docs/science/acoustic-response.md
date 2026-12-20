# Individual acoustic driver responses

## Identity and measurement selection

Use the [electrical response](electrical-response.md) from the selected
version's circuit. Both solution stages retain the immutable solved circuit.
A component UUID identifies a terminal pair, its assignment identifies a
project driver, and the project resolves shared settings. The version
resolves polarity for this component, falling back to the legacy driver
default when the symbol has no override. Inversion acts independently
on each contribution even if the recording is shared. Tolerance metadata
can reuse the nominal solution with an updated circuit snapshot.
A changed electrical circuit, even a reassignment retaining the component UUID, requires
a new solve. The caller must also refresh the resolved electrical loads when
impedance data changes. The circuit alone cannot identify externally supplied
load samples.

Select one original recording from that driver's definition by object identity.
Use the same procedure independently for every available plane and angle,
including 0° and unknown directions. Neither plane nor angle identifies a
unique recording in general. No other plane is required. The single-recording calculation does not mirror directions.
The [driver symmetry policy](../user-guide/measurement-import.md#horizontal-symmetry)
operates separately and preserves the original measurements. Sharing a definition does not share the settings of
different driver instances.

Use common frequency coverage for the selected measurements before solving.
Obtain explicit consent for a reduced range. Retain the original grids, phase,
metadata and file bytes. A distance setting blocks the affected calculation
until disabled. No automatic propagation, baffle or acoustic-center correction
is applied.

## Physical conventions

For calibrated sound pressure level in air, the RMS magnitude is
`p = 20 × 10⁻⁶ Pa × 10^(L/20)`, by inversion of
`L = 20 log10(p / p_ref)` with the airborne reference of ISO 1683.
A measured angle φ in degrees contributes `exp(+jπφ/180)` under the
[project phasor convention](../development/architecture.md#complex-impedance-foundations).
Missing phase cannot supply that factor. An inverted polarity multiplies
the response by −1. A level adjustment G in dB multiplies amplitude by
`10^(G/20)`. None of these operations modifies a recording.

An individual complex response retains the recording's timing reference.
A common microphone position, compatible gain calibration and shared timing
between different recordings cannot be established from filenames, optional
free text or the presence of a phase column. Individual results alone do
not establish suitability for coherent summation.

Keep amplitude reference, phase samples and timing reference separate.
`calibration` and `voltage_rms_v` qualify amplitude. `phase_mode` describes
only how to interpolate phase samples. Neither a finite phase (even 0°)
nor an absolute pressure proves a common time origin. The acoustic response calculation does not
certify a shared timing reference. [Coherent summation](acoustic-summation.md) requires
explicit reference groups. Without evidence or an explicit assumption
the numerical API treats compatibility as unresolved. The
[workspace](../user-guide/simulation-workspace.md#recording-metadata-and-assumptions)
supplies assumed common timing, excitation and amplitude when unspecified.
Its shortest-arc assumption for unknown phase format applies only to actual
phase samples. Neither a missing phase nor a half-turn tie can be repaired
by a reference declaration.

## API and voltage reference

Call `simulation.acoustic_response(project, version_id, electrical, component_id,
measurement, reference)` once per desired combination. Pass an
`AcousticReference` for that recording. The defaults declare unknown
calibration, voltage and phase representation. No imported model fields
or persistent settings are required.

For a linear response measured at a known positive terminal voltage
`V_m` in V RMS, the filtered phasor relative to the source phase is

```text
H = V_terminal / V_input
Y = A exp(jπφ/180) H (|V_input| / V_m) 10^(G/20) s exp(−j2πfτ)
```

Here s is +1 or −1 per version. G and signed τ in seconds belong to the
project driver across versions. Replacing t by t − τ in the positive-exponent
convention gives the negative sign for a positive delay. The source's common
phase cancels in H. The measured phase is retained in its own reference
frame. Voltage amplification is allowed. Using the full terminal voltage
again would count the filter twice.

| Supplied reference | Amplitude A and interpretation |
| --- | --- |
| `calibration="absolute"` and known `voltage_rms_v` | Calibrated pressure as above, including the voltage ratio |
| Relative or unknown calibration and known voltage | Relative amplitude 10^(L/20), including the voltage ratio |
| Any calibration and unknown voltage | Relative amplitude 10^(L/20), omit the excitation ratio entirely and retain H and adjustments |

The table describes the default numerical API. The standard relative
crossover workspace sets `preserve_level=True` for uncalibrated or
incompletely referenced recordings. This keeps imported levels even when
voltage alone is known. The magnitude change is 20 log10(|H|) plus the
project driver level adjustment. Voltage declarations remain available for
compatibility checks. The option cannot bypass calibrated voltage scaling.

Inspect `reference.absolute` before interpreting `level_db`, `magnitude`
and complex `values`. Only absolute results expose `pressure_pa`.
Unknown phase leaves the level and magnitude available but produces NaN
complex values. Zero transfer gives zero amplitude, zero complex output,
−∞ dB and undefined phase even without measured phase. No floor is applied.
Unrepresentable amplitude or arithmetic overflow raises an error. This
float64 calculation targets audio frequencies and physical delays, with
no guarantee of phase resolution for arbitrarily large turn counts.

The immutable result retains original measurement identity, project, version,
driver and component UUIDs, solver `diagnostics` and per-recording `issues`
including unknown voltage, relative scale and phase limitations.

## Frequency alignment

Original knots are selected by exact frequency comparison before interpolation.
For each interior point x bracketed by a and b, use linear interpolation
of level in dB with weight ln(x/a)/ln(b/a). This preserves constant dB per
octave slopes. Use the existing stable log-distance calculation. Interpolate
phase separately with weight (x−a)/(b−a), preserving linear phase from a
constant delay. Cartesian interpolation would join phasors by chords and
can introduce an artificial magnitude dip even at constant pressure.

- `phase_mode="unwrapped"` uses the full signed phase difference.
- `"wrapped"` selects the shortest signed arc and records the assumption.
  The true change must be less than 180° per interval. A half-turn tie
  leaves the interior phase unknown with an ambiguity diagnostic.
- `"unknown"` uses phase only at original coordinates. Missing measured
  phase remains unknown everywhere.

The output angle is principal phase. The original turn count remains in
the recording. Sparse samples cannot resolve hidden turns, sharp notches
or resonances. No automatic detection can certify the shortest arc.
Interpolation is a local approximation without smoothing, extrapolation
or reconstruction of missing data.
