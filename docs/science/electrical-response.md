# Electrical transfer functions and system input impedance

Electrical response analysis post-processes one validated [network solution](network-solver.md)
without reading a project, rebuilding the circuit or solving again. The
calculation requires one independent AC voltage source. A network without
drivers still has an input port. The solver continues to support multiple
sources separately.

## API

Call `electrical_response(result)` with the `NetworkResult` returned by
`solve_network`. For example, continuing the [solver example](network-solver.md#public-api)
with an 8 Ω load directly across a 2 V RMS source,

```python
from loudspeakerstudio.simulation import electrical_response

response = electrical_response(result)
path = response.drivers[load.component_id]
assert path.transfer[0] == 1
assert path.magnitude_db[0] == 0
assert response.input_current_a[0] == 0.25
assert response.impedance_valid[0] and response.input_impedance_ohm[0] == 8
```

The solver records `driver_component_ids` in ascending component UUID order.
The mapping uses this order independently of circuit placement or insertion.
Separate driver elements retain distinct paths even when assigned to one
project driver. The returned frozen `ElectricalResponse` and `DriverTransfer`
objects expose read-only arrays backed by immutable bytes.

| ElectricalResponse field | Meaning |
| --- | --- |
| `frequency_hz` | Original float64 grid shared by all response arrays |
| `circuit` | Immutable solved circuit for downstream driver assignment checks |
| `source_component_id` | UUID of the single independent source |
| `input_voltage_v`, `input_current_a` | Solved input phasors in V RMS and A RMS |
| `input_impedance_ohm` | Complex system input impedance |
| `impedance_magnitude_ohm`, `impedance_phase_deg` | Magnitude in Ω and principal phase in degrees |
| `impedance_valid` | Boolean validity of the finite complex impedance and phase |
| `drivers` | Read-only mapping from component UUID to driver response |
| `diagnostics` | Unchanged solver diagnostics including assumed DCR and ESR |

| DriverTransfer field | Meaning |
| --- | --- |
| `component_id` | Driver element UUID |
| `terminal_voltage_v` | Solved differential voltage in V RMS |
| `transfer` | Dimensionless complex voltage ratio for later acoustic use |
| `magnitude`, `magnitude_db` | Linear magnitude and dB relative to unity |
| `phase_deg`, `phase_valid` | Electrical phase in degrees and its Boolean validity |

## Conventions and equations

Use complex128 RMS phasors with exp(+jωt). For any branch V = V₊ − V₋.
This applies independently to the source and each driver, including floating
terminals. Use the actual solved voltage across the source as Vᵢₙ. The MNA
source current enters its positive terminal. Current delivered into the
passive network has the opposite sign.

```text
I_in = −I_source
Z_in = V_in / I_in
H_k = V_driver,k / V_in
gain_dB = 20 log10(|H_k|)
phase_deg = atan2(Im, Re) × 180 / π
```

The port current includes every connected branch. Dividing by the same
complex input removes its amplitude and phase from H while retaining the
actual driver voltage. Reversing the driver's electrical terminals changes
the sign of H. Electrical resonance may give positive dB. Preserve these
values and the complex ratio without smoothing, per-curve shifts or acoustic
gain, polarity, distance or time adjustments.

## Undefined values and numerical limits

- No source or multiple sources raise `NetworkError("single_source_required")`.
  Zero input voltage prevents normalization and raises `zero_input_voltage`.
- At exactly zero solved output, H and magnitude are zero, dB is −∞,
  `phase_valid` is false and phase is NaN. No near-zero threshold is used.
- At exactly zero solved input current with nonzero drive, impedance magnitude
  is +∞. The complex impedance has NaN in both coordinates, phase is NaN
  and `impedance_valid` is false. Use the mask before consuming those values.
  Other frequencies and driver paths remain available. This represents an
  open input or exact current cancellation in the supplied solution.
- A failed solve produces no input for this API. A finite but tiny current
  is still divided. An unrepresentable result raises `electrical_range`
  with the affected frequency and component UUID. Nonfinite input phasors
  raise `invalid_source_phasor` or `invalid_driver_voltage`.
- Principal phase is in (−180°, 180°]. A voltage close to a null can have
  a sensitive phase. The analysis cannot recover detail lost in the solver
  or distinguish a rounded zero from an exact zero in its supplied phasors.

For each ratio, separate numerator and denominator into a power of two and
a scaled complex value with largest absolute coordinate below one.
The nonzero denominator's scaled squared magnitude lies in [1/4, 2].
Multiply by its conjugate, divide by the scaled squared magnitude and
restore the exponent difference. Use hypot for magnitude. Reject a lost
or subnormal nonzero input coordinate during normalization, nonfinite
magnitudes and nonzero projections rounded to zero on final scaling.
For a subnormal result magnitude, require the restored quotient and its
magnitude to agree with the scaled calculation within √ε relative error,
where ε is float64 machine epsilon. These conservative checks may reject
extreme inputs. No impedance limit or dB floor is imposed.

## Reference checks and timings

[Electrical tests](../../tests/test_electrical.py) cover direct, reversed and
floating loads, dividers, loaded RC and RL filters, an LC resonant voltage
gain, a notch, a balanced bridge and multi-way crossovers. Integrated
references independently interpolate synthetic Cartesian samples on
different grids and reduce each branch by series and parallel combinations.
Validation with explicitly supplied real measurements is pending.

Local measurements used macOS 15.3.2 ARM64, Python 3.13.18 and NumPy 2.5.5.
Each entry is the median per call over seven groups of ten after one warm-up,
on the default 958-point grid. Both circuits used 2.83 V RMS at 37°.
The two-way network had second-order low- and high-pass sections. The
three-way added a four-reactive-component band-pass and a third driver.
Synthetic input records used 163, 245 and (for three-way) 201 points from
15 Hz to 24 kHz.

| Circuit | Solver only | Post-processing only | Complete electrical calculation |
| --- | ---: | ---: | ---: |
| Two-way, 7 components | 5.51 ms | 0.26 ms | 6.12 ms |
| Three-way, 12 components | 9.55 ms | 0.35 ms | 10.69 ms |

Solver-only inputs include resolved driver impedances. The complete run
starts with in-memory records and includes common coverage, grid generation,
driver conversion and interpolation, response snapshots, analytical RLC
evaluation, network solving and post-processing. It excludes file import
and UI work. No timing claims are made for other machines.
