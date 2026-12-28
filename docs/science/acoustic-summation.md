# Coherent acoustic summation

## One measured direction

Call `simulation.coherent_sum(project, version_id, electrical, plane, angle_deg,
references)` once per desired direction. Use the same immutable project snapshot
and [electrical solution](electrical-response.md) for all directions on the
same grid. Refresh the solution if the circuit or resolved loads change.
The result includes the project and version UUIDs, plane, angle and read-only
mappings of individual responses and reference declarations by component UUID.

The selected circuit defines the required components. Each driver element
contributes the single recording at the exact stored plane and angle from its
assigned project driver. Horizontal and vertical 0° are independent queries.
A missing plane or angle cannot supply a direction. A missing vertical sweep
does not block a horizontal result. This exact-direction call does not infer,
mirror or fill angles. For the separate rules governing derived directions
in the workspace, see [horizontal symmetry](../user-guide/measurement-import.md#horizontal-symmetry).

No direction is added to another or assigned a weight. In particular 0° and
360°, or −180° and +180°, are separate queries under the existing
[import convention](../user-guide/measurement-import.md). Conflicting
full-turn aliases within the requested plane block the sum. The
[workspace](audit-measurements.md) also resolves equivalent labels across
drivers and shares front and rear axes between planes for
[spatial analysis](spinorama.md#coordinates-and-support).

Repeated assignments to the same project driver block the total unless
`distinct_radiators` contains that driver UUID in a frozenset. This explicitly
confirms that each component represents a separate acoustic contribution in
this configuration. It does not model multiple coils on one diaphragm.

## Measurement evidence

Key `references` by the original `AcousticMeasurement` objects. For each,
supply a `SummationReference` containing the [acoustic reference](acoustic-response.md)
and independent evidence of compatibility. A `ReferenceGroup` name identifies
one common reference within its category. Use the same name only for directly
compatible recordings. The caller specifies `"known"` for documented evidence
or `"assumed"` for a documented assumption. The simulation cannot
verify the caller's evidence. It never interprets filenames or free text.

For example, for recordings with documented calibration, voltage and timing,

```python
from loudspeakerstudio.simulation import (
    AcousticReference,
    ReferenceGroup,
    SummationReference,
    coherent_sum,
)

reference = SummationReference(
    acoustic=AcousticReference(
        calibration="absolute", voltage_rms_v=2.83, phase_mode="unwrapped"
    ),
    timing=ReferenceGroup("common trigger", "known"),
)
result = coherent_sum(
    project,
    version_id,
    electrical,
    plane,
    0.0,
    {recording: reference for recording in on_axis_recordings},
)
```

- Every non-silent response requires the same timing group. This covers
  compatible time origin, microphone geometry and phase convention. A timing
  assumption cannot supply missing phase samples or resolve a half-turn tie.
- Absolute RMS Pa require calibrated SPL and known measurement excitation for
  every contribution. These pressures already share the 20 µPa reference.
- Relative responses require a shared `amplitude` group certifying that the
  **resulting** linear amplitudes are directly comparable at this excitation.
  Mixing relative amplitudes with Pa is rejected even with matching labels.
- For each unknown measurement voltage, explicitly set
  `assume_compatible_excitation=True` as well. This confirms compatibility
  with the other contributions after their respective voltage handling.
  No voltage is invented. Reassess the assumption if the drive changes.
- Assumed group membership, unknown-voltage confirmations and confirmed
  separate radiators are recorded in structured diagnostics. Individual
  results retain their original reference, recording and acoustic issues.
  Electrical diagnostics are retained once on the combined result.

The [relative workspace](../user-guide/simulation-workspace.md) supplies assumed timing,
amplitude and applicable excitation compatibility automatically. This does
not certify the measurement setup. Differing known drive voltages block
summation of unscaled levels. Calibrated pressure and relative amplitudes
cannot be mixed. Repeated radiators require separate authorization.
The desktop passes the same effective circuit snapshot to electrical and
acoustic calculations. Direct API callers retain strict checks on every
driver in their supplied circuit.

## Calculation

Choose the grid with `common_frequency_coverage` for the required impedance
and acoustic records. Obtain explicit consent before reducing the range.
Each [individual response](acoustic-response.md) is calculated once directly
on the electrical grid. No second interpolation, extrapolation or additional
electrical, polarity, level or delay adjustment occurs.

By linear superposition at the same observation point, the real time-domain
pressures share the factor √2 exp(+j2πft) inside the real-part operation.
Factoring it out leaves the sum of complex RMS phasors at each frequency.

```text
P = Σ P_k
M = |P|
L = 20 log10(M / R)
φ = atan2(Im P, Re P) in degrees
```

R is 20 µPa for absolute SPL and unity on the agreed relative scale.
Check `total.absolute` before labeling levels. Only absolute totals expose
`pressure_pa`. Two contributions need one complex addition. For three or
more, Python's `math.fsum` accumulates real and imaginary parts separately
with partial sums to reduce cancellation error. Only exact zero gives −∞ dB
and undefined phase (NaN). A residual in the input phasors remains a residual.
Deep nulls are sensitive to measurement uncertainty and floating-point
rounding. The calculation does not establish accuracy beyond its inputs.

The [on-axis delay diagram](group-delay.md) uses the final complex sum
for Group Delay. Each driver curve uses its own filtered complex response.
Interference can change the system delay. These observations preserve
the summation inputs.

## Availability and diagnostics

| Status | Meaning |
| --- | --- |
| `complete` | All required contributions are available and compatible on the whole grid |
| `incomplete` | Unfinished electrical branch, undefined required phase or partial driver coverage |
| `unavailable` | No drivers or no usable recordings at this direction and grid |
| `invalid` | Incompatible or unresolved references, stale circuit, unsupported correction or numerical failure |

Only `complete` has a total. A single missing nonzero phasor blocks the whole
direction. Inspect individual responses for available samples. Zero transfer
can yield a valid zero contribution with undefined phase. A missing recording
never counts as silence.

Pass a caught `NetworkError` in place of the electrical response to retain
the failure code, component and node UUIDs and failing frequency. Even with
a successful solve, a dangling load can have zero voltage. A depth-first
search retains the source's biconnected edge block. These edges lie on
source-terminal paths, including parallel branches and balanced bridges.
A driver attached through only one junction fails this check in a direct
API call. The desktop makes the same topology check before solving. Connectivity alone cannot prove intent or
validate a physical measurement.
